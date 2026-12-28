// One transparent live retry. No FFmpeg arguments or media URLs go to our log.
#define _GNU_SOURCE
#include <unistd.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <signal.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>

static volatile sig_atomic_t stopping, child;
static void stop(int sig) {
    int saved=errno;
    stopping=sig;
    if(child>0) kill(child,sig);
    errno=saved;
}
static int failed_video(const char *s) {
    const char *const messages[]={
        "Error during encoding: invalid video parameters",
        "Error submitting video frame to the encoder",
        "Error reinitializing filters", "Error initializing filters",
        "Failed to inject frame into filter network", "Error creating a VPP",
        "Failed to configure output pad on Parsed_scale_vaapi",
        "Failed to configure output pad on Parsed_pad_vaapi",
        "Failed to initialise VAAPI", "Failed to initialize VAAPI",
        "Device failed", NULL
    };
    for(int i=0;messages[i];++i) if(strcasestr(s,messages[i]))return 1;
    return 0;
}
static int run(char **v) {execv(v[0],v);perror("Live encoder exec");return 127;}
int main(int argc,char **argv) {
    if(argc<7)return 2;
    int n=atoi(argv[2]);
    if(n<1 || n>argc-5)return 2;
    char **normal=argv+3, **original=normal+n;
    // Put options before the final playlist path. Preserve all original arguments.
    char **hw=calloc((size_t)argc+4,sizeof(*hw));
    if(!hw)return 1;
    hw[0]=argv[1];
    memcpy(hw+1,normal,(n-1)*sizeof(char*));
    hw[n]="-hls_flags";hw[n+1]="+temp_file+omit_endlist";hw[n+2]=normal[n-1];
    char *codec=NULL;
    for(int i=0;i<n-1;i++) if(!strcmp(normal[i],"-codec:v:0"))codec=normal[i+1];
    if(!codec || (strcmp(codec,"h264_qsv") && strcmp(codec,"hevc_qsv")))return 2;
    int fds[2];
    if(pipe2(fds,O_CLOEXEC))return 1;
    struct sigaction sa={.sa_handler=stop};
    sigemptyset(&sa.sa_mask);
    sigaction(SIGTERM,&sa,NULL);sigaction(SIGINT,&sa,NULL);sigaction(SIGHUP,&sa,NULL);
    pid_t parent=getpid(), pid=fork();
    if(pid<0)return 1;
    if(!pid){
        signal(SIGTERM,SIG_DFL);signal(SIGINT,SIG_DFL);signal(SIGHUP,SIG_DFL);
        // Jellyfin can force-kill a stopped job. Never leave its encoder behind.
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=parent)_exit(1);
        if(dup2(fds[1],STDERR_FILENO)<0)_exit(1);
        close(fds[0]);close(fds[1]);
        _exit(run(hw));
    }
    child=pid;
    if(stopping)kill(pid,stopping);
    close(fds[1]);
    int failure=0, status=0;
    char buf[16385];
    size_t carry=0;
    for(;;){
        ssize_t got=read(fds[0],buf+carry,sizeof(buf)-1-carry);
        if(got<0 && errno==EINTR)continue;
        if(got<=0)break;
        size_t end=carry+(size_t)got;
        buf[end]=0;
        if(!failure)failure=failed_video(buf);
        for(size_t pos=carry;pos<end;){
            ssize_t w=write(STDERR_FILENO,buf+pos,end-pos);
            if(w<0 && errno==EINTR)continue;
            if(w<=0)break;
            pos+=(size_t)w;
        }
        carry=end>256?256:end;
        memmove(buf,buf+end-carry,carry);
    }
    close(fds[0]);
    while(waitpid(pid,&status,0)<0)if(errno!=EINTR)return 1;
    child=0;
    if(!WIFEXITED(status))return 128+WTERMSIG(status);
    int code=WEXITSTATUS(status);
    if(stopping || !code || code==255 || !failure){
        // For a finite input preserve the normal HLS finish on clean EOF.
        if(!code && !stopping){
            int fd=open(normal[n-1],O_WRONLY|O_APPEND|O_NOFOLLOW|O_NONBLOCK);
            if(fd>=0){ssize_t written=write(fd,"#EXT-X-ENDLIST\n",15);(void)written;close(fd);}
        }
        return code;
    }
    int count=(int)(argv+argc-original);
    char **retry=calloc((size_t)count+4,sizeof(*retry));
    if(!retry)return code;
    retry[0]="/live/ffmpeg-compat";
    memcpy(retry+1,original,(count-1)*sizeof(char*));
    retry[count]="-hls_flags";retry[count+1]="+temp_file+append_list";
    retry[count+2]=original[count-1];
    if(stopping)return code;
    fprintf(stderr,"Live scaling v2: retry %s\n",codec);
    // exec replaces the supervisor. The compatibility encoder cannot loop back.
    return run(retry);
}
