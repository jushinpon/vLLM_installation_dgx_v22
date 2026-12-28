#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP qw(encode_json decode_json);
use File::Path qw(make_path);
use Digest::SHA qw(sha256_hex);
use POSIX qw(strftime);

my $GATEWAY_DIR    = '/local_opt/lab-vllm-gateway';
my $STUDENTS_FILE  = "$GATEWAY_DIR/config/students_tokens.json";
my $CONFIG_FILE    = "$GATEWAY_DIR/config/gateway_config.json";
my $NGINX_CONF     = '/etc/nginx/conf.d/vllm-gateway.conf';
my $NGINX_MAIN     = '/etc/nginx/nginx.conf';
my $NGINX_LOG      = '/var/log/nginx/vllm-gateway-access.log';
my $NGINX_ERR_LOG  = '/var/log/nginx/vllm-gateway-error.log';
my $PID_FILE       = '/var/run/nginx.pid';

my $action = shift @ARGV || 'status';
sub secure_gateway_files {
    chmod 0600, $STUDENTS_FILE if -f $STUDENTS_FILE;
    chmod 0600, $CONFIG_FILE if -f $CONFIG_FILE;
}


sub main {
    my $actions = {
        setup             => \&setup,
        install           => \&setup,
        start             => sub { generate_nginx_config(); nginx_sys('start') },
        stop              => sub { nginx_sys('stop') },
        restart           => sub { generate_nginx_config(); nginx_sys('restart') },
        reload            => sub { generate_nginx_config(); nginx_sys('reload') },
        status            => \&show_status,
        generate          => \&generate_nginx_config,
        'add-student'     => \&add_student,
        'remove-student'  => \&remove_student,
        'set-student-limits' => \&set_student_limits,
        'list-students'   => \&list_students,
        help              => \&usage,
    };

    if (my $code = $actions->{$action}) {
        $code->();
    } else {
        die "Unknown action: $action\n";
    }
}

sub setup {
    secure_gateway_files();
    print "=== Installing nginx... ===\n";
    my $inst = system("rpm -q nginx >/dev/null 2>&1");
    if ($inst != 0) {
        my $out = `yum install -y nginx 2>&1`;
        print $out;
        die "nginx install failed" if $?;
    } else {
        print "nginx already installed\n";
    }

    make_path('/etc/nginx/conf.d');
    make_path('/local_opt/lab-vllm-gateway/run');
    make_path('/local_opt/lab-vllm-gateway/logs');
    make_path('/local_opt/lab-vllm-gateway/config');

    generate_nginx_config();
    nginx_sys('enable');
    if (system('systemctl is-active --quiet nginx') == 0) {
        nginx_sys('reload');
    } else {
        nginx_sys('start');
    }

    print "Gateway setup OK. Port 9000 -> node13:8000\n";
}

sub generate_nginx_config {
    secure_gateway_files();
    my $cfg = read_config();
    my $students = read_students();

    # upstream_host/upstream_port (optional) override the nginx upstream, e.g.
    # to route through the mel-normalizer reasoning_effort shim on 127.0.0.1:8010.
    my $backend_host = $cfg->{upstream_host} || $cfg->{backend_host} || 'node13';
    my $backend_port = $cfg->{upstream_port} || $cfg->{backend_port} || 8000;
    my $gw_port      = $cfg->{gateway_port} || 9000;
    my $public_model = $cfg->{public_model_name} || 'mel_llm';
    my $rpm_limit    = $cfg->{rpm_limit} || 60;
    my $client_to    = $cfg->{client_timeout} || 60;
    my $down_to      = $cfg->{downstream_timeout} || 600;
    my $hard_to      = $cfg->{request_hard_timeout} || 900;
    my $default_concurrent = $cfg->{max_concurrent_per_student} || 4;
    $default_concurrent = 4 unless $default_concurrent =~ /^\d+$/ && $default_concurrent > 0;

    my $backend = "http://$backend_host:$backend_port";

    my $map_entries = '';
    my %student_limits;
    for my $sid (sort keys %$students) {
        my $s = $students->{$sid};
        next unless $s->{enabled};
        my $token = $s->{token};
        next unless $token;
        $map_entries .= "    \"Bearer $token\" \"$sid\";\n";

        my $limit = $s->{max_concurrent};
        $limit = $default_concurrent unless defined $limit && $limit =~ /^\d+$/ && $limit > 0;
        $student_limits{$limit}{$sid} = 1;
    }

    # nginx 1.14 cannot use a variable as the numeric limit_conn value.  Build
    # one zone per distinct limit and route each student into exactly one zone
    # with an empty key in all other zones.  This gives us default=4 with
    # per-student overrides such as dsh/hermes=6.
    my $concurrency_maps = '';
    my $concurrency_zones = '';
    my $concurrency_directives = '';
    for my $limit (sort { $a <=> $b } keys %student_limits) {
        my $key = "gw_conn_key_$limit";
        my $zone = "gw_conc_$limit";
        my $default_value = ($limit == $default_concurrent) ? '$gw_student_id' : '""';
        $concurrency_maps .= "map \$gw_student_id \$${key} {\n";
        $concurrency_maps .= "    default $default_value;\n";
        for my $sid (sort keys %{ $student_limits{$limit} }) {
            next if $limit == $default_concurrent;
            $concurrency_maps .= "    \"$sid\" \$gw_student_id;\n";
        }
        if ($limit == $default_concurrent) {
            for my $other_limit (keys %student_limits) {
                next if $other_limit == $default_concurrent;
                for my $sid (sort keys %{ $student_limits{$other_limit} }) {
                    $concurrency_maps .= "    \"$sid\" \"\";\n";
                }
            }
        }
        $concurrency_maps .= "}\n\n";
        $concurrency_zones .= "limit_conn_zone \$${key} zone=${zone}:10m;\n";
        $concurrency_directives .= "        limit_conn $zone $limit;\n";
    }

    my $conf = <<"NGINX_CONF";
# Auto-generated by deploy_nginx_gateway_v022_qwen35b.pl
# Generated: @{[strftime('%Y-%m-%d %H:%M:%S', localtime)]}

limit_req_zone \$http_authorization zone=gw_rl:10m rate=${rpm_limit}r/m;

# Deliberately excludes Authorization and request bodies.  This is sufficient
# to correlate an authenticated student ID with an upstream failure.
log_format vllm_forensics 'time=\$time_iso8601 student=\$gw_student_id client=\$remote_addr '
                           'connection=\$connection/\$connection_requests mode=\$http_x_hermes_mode '
                           'request="\$request" status=\$status bytes=\$body_bytes_sent '
                           'request_length=\$request_length request_time=\$request_time '
                           'upstream_addr=\$upstream_addr upstream_status=\$upstream_status '
                           'upstream_response_time=\$upstream_response_time user_agent="\$http_user_agent"';

map \$http_authorization \$gw_student_id {
    default     "";
$map_entries
}

$concurrency_zones
$concurrency_maps

server {
    listen $gw_port;
    server_name _;

    access_log $NGINX_LOG vllm_forensics;
    error_log  $NGINX_ERR_LOG warn;

    client_max_body_size 100m;
    proxy_connect_timeout ${client_to}s;
    proxy_read_timeout    ${hard_to}s;
    proxy_send_timeout    ${hard_to}s;

    # JSON (OpenAI-style) bodies for gateway-level errors so Hermes / OpenAI SDK
    # clients surface a readable message instead of nginx's default HTML page.
    error_page 413 = \@gw_413;
    error_page 429 = \@gw_429;
    error_page 502 = \@gw_502;
    error_page 504 = \@gw_504;

    location \@gw_413 {
        internal;
        default_type application/json;
        return 413 '{"error":{"message":"request body too large (limit 100 MB)","type":"invalid_request_error","param":null,"code":413}}';
    }
    location \@gw_429 {
        internal;
        default_type application/json;
        add_header Retry-After 5 always;
        return 429 '{"error":{"message":"gateway rate or concurrency limit reached; retry after a few seconds","type":"rate_limit_error","param":null,"code":429}}';
    }
    location \@gw_502 {
        internal;
        default_type application/json;
        return 502 '{"error":{"message":"model backend unavailable; retry shortly","type":"api_error","param":null,"code":502}}';
    }
    location \@gw_504 {
        internal;
        default_type application/json;
        return 504 '{"error":{"message":"model backend timed out; request may be too long, try again","type":"api_error","param":null,"code":504}}';
    }

    location = /healthz {
        access_log off;
        default_type application/json;
        return 200 '{"status":"ok","public_model":"$public_model","backend_host":"$backend_host","backend_port":$backend_port,"gateway_port":$gw_port}';
    }

    location = /metrics {
        default_type application/json;
        if (\$gw_student_id = "") {
            add_header WWW-Authenticate 'Bearer realm="vllm-gateway-metrics"' always;
            return 401 '{"error":{"message":"missing or invalid token","type":"authentication_error","param":null,"code":401}}';
        }

        proxy_pass $backend/metrics;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $backend_host:$backend_port;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_buffering off;
    }

    location /v1/ {
        default_type application/json;
        if (\$gw_student_id = "") {
            add_header WWW-Authenticate 'Bearer realm="vllm-gateway"' always;
            return 401 '{"error":{"message":"missing or invalid token","type":"authentication_error","param":null,"code":401}}';
        }

        limit_req zone=gw_rl burst=20 nodelay;
        limit_req_status 429;
$concurrency_directives        limit_conn_status 429;

        proxy_pass $backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Host $backend_host:$backend_port;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Student-ID \$gw_student_id;
        proxy_set_header X-Gateway-Connection "\$connection-\$connection_requests-\$msec";

        proxy_set_header X-Accel-Buffering no;
        proxy_buffering off;

        proxy_next_upstream error timeout invalid_header http_500 http_502 http_503;
    }
}
NGINX_CONF

    open my $fh, '>', $NGINX_CONF or die "Cannot write $NGINX_CONF: $!\n";
    print $fh $conf;
    close $fh;
    chmod 0600, $CONFIG_FILE if -f $CONFIG_FILE;
    print "Generated: $NGINX_CONF\n";
}

sub nginx_sys {
    my ($cmd) = @_;
    if ($cmd eq 'enable') {
        system('systemctl enable nginx 2>&1');
    } elsif ($cmd eq 'start') {
        system('systemctl start nginx 2>&1');
        print "nginx started\n";
    } elsif ($cmd eq 'stop') {
        system('systemctl stop nginx 2>&1');
        print "nginx stopped\n";
    } elsif ($cmd eq 'restart') {
        system('systemctl restart nginx 2>&1');
        print "nginx restarted\n";
    } elsif ($cmd eq 'reload') {
        system('nginx -t 2>&1') and die "nginx config test failed";
        system('systemctl reload nginx 2>&1');
        print "nginx reloaded\n";
    }
}

sub show_status {
    my $cfg = read_config();
    my $backend_host = $cfg->{upstream_host} || $cfg->{backend_host} || 'node13';
    my $backend_port = $cfg->{upstream_port} || $cfg->{backend_port} || 8000;
    my $gw_port = $cfg->{gateway_port} || 9000;

    print "=== nginx status ===\n";
    my $nginx_running = `systemctl is-active nginx 2>/dev/null`; chomp $nginx_running;
    print "nginx: $nginx_running\n";
    if ($nginx_running eq 'active') {
        print "Config: $NGINX_CONF\n";
        print "Listen: port $gw_port\n";
    }

    print "\n=== Backend health ===\n";
    my $health = `curl -s -o /dev/null -w '%{http_code}' http://$backend_host:$backend_port/health 2>/dev/null`;
    print "$backend_host:$backend_port: HTTP $health\n";

    print "\n=== Gateway health ===\n";
    my $gw_health = `curl -s http://127.0.0.1:$gw_port/healthz 2>/dev/null`;
    print "$gw_health\n";

    print "\n=== Students ===\n";
    list_students();
}

sub read_config {
    if (-f $CONFIG_FILE) {
        open my $fh, '<', $CONFIG_FILE or die "Cannot read $CONFIG_FILE: $!\n";
        local $/;
        return decode_json(<$fh>);
    }
    return {
        backend_host => 'node13',
        backend_port => 8000,
        gateway_port => 9000,
        public_model_name => 'mel_llm',
        rpm_limit => 60,
        client_timeout => 60,
        downstream_timeout => 600,
        request_hard_timeout => 900,
    };
}

sub read_students {
    return {} unless -f $STUDENTS_FILE;
    open my $fh, '<', $STUDENTS_FILE or die "Cannot read $STUDENTS_FILE: $!\n";
    local $/;
    my $raw = decode_json(<$fh>);
    return $raw->{students} || {};
}

sub write_students {
    secure_gateway_files();
    my ($data) = @_;
    make_path("$GATEWAY_DIR/config");
    open my $fh, '>', $STUDENTS_FILE or die "Cannot write $STUDENTS_FILE: $!\n";
    print $fh encode_json({students => $data}) . "\n";
    close $fh;
    chmod 0600, $STUDENTS_FILE or die "Cannot chmod $STUDENTS_FILE: $!\n";
}

sub gen_token {
    my $raw = shift @_ // time . rand(99999);
    return sha256_hex($raw);
}

sub add_student {
    my $sid = shift @ARGV || '';
    if ($sid =~ /^--student-id=(.+)$/) { $sid = $1 }

    my %opts;
    for (@ARGV) {
        if (/^--student-id=(.+)$/)     { $sid = $1 }
        elsif (/^--token=(.+)$/)       { $opts{token} = $1 }
        elsif (/^--allow-ip=(.+)$/)    { $opts{allow_ip} = $1 }
        elsif (/^--max-concurrent=(.+)$/){ $opts{max_concurrent} = $1 }
        elsif (/^--rpm-limit=(.+)$/)   { $opts{rpm_limit} = $1 }
    }

    die "Usage: add-student --student-id=ID [--token=TOKEN] [--allow-ip=IP]\n" unless $sid;

    my $students = read_students();
    die "Student '$sid' already exists\n" if exists $students->{$sid};

    $opts{token} ||= gen_token($sid . time . rand(99999));
    $opts{enabled} = JSON::PP::true;
    $opts{created_at} = strftime('%Y-%m-%d %H:%M:%S', localtime);
    $opts{updated_at} = $opts{created_at};

    $students->{$sid} = \%opts;
    write_students($students);

    generate_nginx_config();
    nginx_sys('reload');

    print "Added student: $sid\n";
    print "  Token: $opts{token}\n";
    print "  Model: " . (read_config()->{public_model_name} || 'mel_llm') . "\n";
}

sub remove_student {
    my $sid = shift @ARGV || '';
    if ($sid =~ /^--student-id=(.+)$/) { $sid = $1 }
    for (@ARGV) { $sid = $1 if /^--student-id=(.+)$/ }
    die "Usage: remove-student --student-id=ID\n" unless $sid;

    my $students = read_students();
    die "Student '$sid' not found\n" unless delete $students->{$sid};
    write_students($students);

    generate_nginx_config();
    nginx_sys('reload');
    print "Removed student: $sid\n";
}

sub set_student_limits {
    my $sid = shift @ARGV || '';
    $sid = $1 if $sid =~ /^--student-id=(.+)$/;
    my %opts;
    for (@ARGV) {
        if (/^--student-id=(.+)$/)     { $sid = $1 }
        elsif (/^--max-concurrent=(.+)$/){ $opts{max_concurrent} = $1 }
        elsif (/^--rpm-limit=(.+)$/){ $opts{rpm_limit} = $1 }
        elsif (/^--allow-ip=(.+)$/)    { $opts{allow_ip} = $1 }
        elsif (/^--clear-student-limits$/) { $opts{clear_student_limits} = 1 }
    }
    die "Usage: set-student-limits --student-id=ID [--max-concurrent=N] [--rpm-limit=N]\n" unless $sid;

    my $students = read_students();
    die "Student '$sid' not found\n" unless exists $students->{$sid};

    my $s = $students->{$sid};
    if ($opts{clear_student_limits}) {
        delete $s->{max_concurrent};
        delete $s->{rpm_limit};
    }
    $s->{max_concurrent} = $opts{max_concurrent} if $opts{max_concurrent};
    $s->{rpm_limit} = $opts{rpm_limit} if $opts{rpm_limit};
    $s->{allow_ip} = $opts{allow_ip} if $opts{allow_ip};
    $s->{updated_at} = strftime('%Y-%m-%d %H:%M:%S', localtime);
    write_students($students);

    generate_nginx_config();
    nginx_sys('reload');
    print "Updated limits for: $sid\n";
}

sub mask_token {
    my ($t) = @_;
    return '-' unless defined $t && length $t;
    return '***' if length($t) <= 8;
    return '***' . substr($t, -4);
}

sub list_students {
    my $students = read_students();
    unless (keys %$students) {
        print "(no students)\n";
        return;
    }
    for my $sid (sort keys %$students) {
        my $s = $students->{$sid};
        printf "  %-20s token=%s  ip=%s  rpm=%s  concurrent=%s\n",
            $sid,
            mask_token($s->{token}),
            $s->{allow_ip} || '(any)',
            $s->{rpm_limit} || 'default',
            $s->{max_concurrent} || 'default';
    }
}

sub usage {
    print <<"USAGE";
Usage: deploy_nginx_gateway_v022_qwen35b.pl ACTION [options]

Actions:
   setup                    Install nginx + generate config
  start|stop|restart|reload
  generate                 Regenerate nginx config (no restart)
  status                   Show nginx, backend, gateway status
  add-student              --student-id=ID [--token=TOKEN] [--allow-ip=IP]
  remove-student           --student-id=ID
  set-student-limits       --student-id=ID [--rpm-limit=N] [--max-concurrent=N]
  list-students
USAGE
}

main();
