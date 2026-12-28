use strict;
use IO::Socket::INET;
my $server=IO::Socket::INET->new(LocalAddr=>'127.0.0.1',LocalPort=>19991,Listen=>4,ReuseAddr=>1) or die $!;
open my $ready,'>', '/tmp/ready';close $ready;
$SIG{PIPE}='IGNORE';
for my $i(1..3) {
 my $c=$server->accept() or die $!;
 while (<$c>){last if /^\r?$/;}
 print STDERR "fixture request $i\n";
 my $file=$i==1?'/live/first.ts':'/live/second.ts';
 open my $f,'<',$file or die $!;
 print $c "HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Type: video/mp2t\r\n\r\n";
 while(read($f,my $b,65536)){last unless print $c $b;}
 close $c;
}
