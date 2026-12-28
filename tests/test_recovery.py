import subprocess as sp,tempfile,shutil,json,sys,re
from pathlib import Path
here=Path(__file__).resolve().parent
mount=here.parent/'quicksync/bin'
if len(sys.argv)!=2: raise SystemExit("Pass the local Jellyfin image name or ID")
image=sys.argv[1]
def source(sizes):
    parts=[]
    for i,s in enumerate(sizes):
        parts.append(sp.check_output(f'ffmpeg -v error -f lavfi -i testsrc2=s={s}:r=30000/1001 -t 2.002 -c:v libx264 -threads 3 -preset ultrafast -g 30 -output_ts_offset {i*2.002} -f mpegts -'.split()))
    return sp.check_output(f'ffmpeg -v error -i - -f lavfi -i anullsrc=r=48000:cl=stereo -t {len(sizes)*2.002} -c:v copy -c:a aac -f mpegts -'.split(),input=b''.join(parts))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for n in ('ffmpeg','ffmpeg-compat','live-recover'):shutil.copy2(mount/n,d/n)
    shutil.copy2(here/'feed.pl',d)
    key='b'*32
    (d/'first.ts').write_bytes(source(['1920x1080']*7+['640x360']*2))
    (d/'second.ts').write_bytes(source(['640x360','1280x720','960x540','1920x1080','1280x720']))
    for c in ['h264_qsv','hevc_qsv']:
        path='http://127.0.0.1:19991/LiveTv/LiveStreamFiles/'+'a'*32+'/stream.ts'
        a=f'''-v info -fflags +igndts -f mpegts
        -init_hw_device vaapi=va:/dev/dri/renderD128,driver=iHD -init_hw_device qsv=qs@va
        -filter_hw_device qs -hwaccel vaapi -hwaccel_output_format vaapi -noautorotate
        -i {path} -noautoscale -sn -codec:v:0 {c} -preset veryfast -b:v 10000000
        -g:v:0 180 -keyint_min:v:0 180 -vf
        setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale_vaapi=format=nv12:extra_hw_frames=24,hwmap=derive_device=qsv,format=qsv
        -codec:a:0 libmp3lame -ac 2 -copyts -avoid_negative_ts disabled
        -f hls -hls_time 6 -hls_segment_type mpegts -start_number 0 -hls_base_url hls/{key}/
        -hls_segment_filename /transcodes/{key}%d.ts -hls_playlist_type event
        -hls_list_size 0 -y /transcodes/{key}.m3u8'''.split()
        for mode in ['failure','healthy','player','quit','abort','source']:
            original=(mount/'ffmpeg').read_text()
            # Reproduce the original QSV -15 bug in a temporary wrapper only.
            if mode in ('failure','player'):original=re.sub(r'scale_vaapi=w=1920:.*?,hwmap=', 'scale_vaapi=format=nv12:extra_hw_frames=24,hwmap=',original)
            (d/'ffmpeg').write_text(original)
            out=d/'segments';out.mkdir(exist_ok=True)
            for p in out.iterdir():
                if p.is_dir():shutil.rmtree(p)
                else:p.unlink()
            pod=['podman','run','--rm','--pull=never','--network=none','--userns=keep-id','--device=/dev/dri/renderD128','-v',str(d)+':/live:ro,Z','-v',str(out)+':/transcodes:Z','--entrypoint=/bin/bash',image]
            script='perl /live/feed.pl & server=$!; trap "kill $server 2>/dev/null || :" EXIT; for n in {1..50}; do [[ -f /tmp/ready ]] && break; sleep .02; done; /live/ffmpeg "$@"'
            if mode in ('player','quit','abort','source'):
                if mode=='source':
                    script='exec /live/ffmpeg "$@"'
                else:
                    script=script.split('; /live/ffmpeg')[0]+r"""
                    mkdir -p /transcodes/hls; ln -s .. /transcodes/hls/KEY
                    /live/ffmpeg "$@" &
                    watch=$!
                    for n in {1..300}; do
                      [[ -s /transcodes/KEY.m3u8 ]] && break
                      sleep .05
                    done
                    test -s /transcodes/KEY.m3u8 || exit 84
                    if [[ MODE == player ]]; then
                      /live/client -v error -live_start_index 0 -select_streams v -count_packets -show_entries stream=nb_read_packets -of csv=p=0 /transcodes/KEY.m3u8 || exit 82
                      wait "$watch"
                    else
                      read -r worker < /proc/$watch/task/$watch/children || :
                      [[ -n $worker ]] || exit 80
                      kill -SIGNAL "$watch"
                      wait "$watch" || :
                      for n in {1..50}; do
                        ! test -e /proc/$worker/status && break
                        grep -q 'State:.*Z' /proc/$worker/status && break
                        sleep .1
                      done
                      if test -e /proc/$worker/status && ! grep -q 'State:.*Z' /proc/$worker/status; then exit 81; fi
                    fi
                    """.replace('KEY',key).replace('MODE',mode).replace('SIGNAL','TERM' if mode=='quit' else 'KILL').replace('/live/client','/usr/lib/jellyfin-ffmpeg/ffprobe')
                extra=a.copy()
                extra[extra.index('-i'):extra.index('-i')]=['-readrate','2']
                check=sp.run(pod+['-c',script,'test',*extra],capture_output=True,timeout=55)
                log=check.stderr.decode(errors='replace')
                print(c,mode,check.returncode,check.stdout[:80],log.count('fixture request'),log.count('Live scaling v2: retry'),flush=True)
                if mode=='source':
                    assert check.returncode!=0 and not 'Live scaling v2: retry' in log
                elif mode=='player':
                    if check.returncode: print(log[-500:])
                    assert check.returncode==0 and int(check.stdout.splitlines()[0].split(b',')[0])>=710 and log.count('fixture request')==2
                else:
                    if check.returncode:print(log[-500:])
                    assert check.returncode==0 and log.count('fixture request')==1 and not 'Live scaling v2: retry' in log
                continue
            r=sp.run(pod+['-c',script,'test',*a],capture_output=True,timeout=55)
            log=r.stderr.decode(errors='replace')
            pl=(out/(key+'.m3u8')).read_text() if (out/(key+'.m3u8')).exists() else ''
            print(c,mode,r.returncode,log.count('fixture request'),log.count('Live scaling v2: retry'),pl.replace(key,'ID')[-360:],flush=True)
            if r.returncode or (mode=='failure' and 'retry' not in log):print(log[-800:])
            assert r.returncode==0 and log.count('fixture request')==(2 if mode=='failure' else 1)
            assert pl.count('#EXT-X-ENDLIST')==1 and pl.endswith('#EXT-X-ENDLIST\n')
            assert pl.count('#EXT-X-DISCONTINUITY')==(1 if mode=='failure' else 0)
            if mode=='failure':assert 'invalid video parameters (-15)' in log and log.count('Live scaling v2: retry')==1
            paths=[x for x in pl.splitlines() if x and not x.startswith('#')]
            assert paths==[f'hls/{key}/{key}{n}.ts' for n in range(len(paths))]
            for part in pl.split('#EXT-X-DISCONTINUITY'):
                segments=[out/Path(x).name for x in part.splitlines() if x.endswith('.ts')]
                assert len(segments)>=2
                data=b''.join(s.read_bytes() for s in segments)
                p=sp.run('ffprobe -threads 3 -v error -select_streams v -show_entries frame=width,height -of json -'.split(),input=data,capture_output=True,check=True)
                frames=json.loads(p.stdout)['frames']
                assert not p.stderr and len(frames)>=290 and all((f['width'],f['height'])==(1920,1080) for f in frames)
                print('decoded',len(frames),flush=True)
