#!/bin/bash
# Render from the 44-second launch master and actual Chrome captures.
set -eu
cd "$(dirname "$0")"
ffmpeg -hide_banner -loglevel error -filter_complex_threads 3 -i "$1" -i film101440.jpg -i aud.jpg -i aud-compare.jpg -i test14-1440.jpg -filter_complex "
[0:v]split=2[x][y];[x]trim=end_frame=1005,setpts=PTS-STARTPTS,setsar=1,format=yuv420p[a];[y]trim=start_frame=1005,setpts=PTS-STARTPTS,setsar=1,format=yuv420p[b];
[1:v]scale=2880:-2,crop=2880:1620,zoompan=z='1+0.0035*on':x='iw-iw/zoom':y='ih/2-ih/zoom/2':d=45:s=1920x1080:fps=30,setsar=1,format=yuv420p[c];
[2:v]scale=2880:-2,crop=2880:1620,zoompan=z='1.18+0.002*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=75:s=1920x1080:fps=30,setsar=1,format=yuv420p[d];
[3:v]scale=2880:-2,crop=2880:1620:0:0,zoompan=z='1.08-0.0013*on':x='iw-iw/zoom':y=0:d=60:s=1920x1080:fps=30,setsar=1,format=yuv420p[e];
[4:v]scale=2880:-2,crop=2880:1620:0:0,zoompan=z='1+0.007*on':x='iw-iw/zoom':y=0:d=60:s=1920x1080:fps=30,setsar=1,format=yuv420p[f];
[a][c][d][e][f][b]concat=n=6:v=1:a=0[v];
[0:a]asplit=2[aa][bb];[aa]atrim=end=33.5,asetpts=PTS-STARTPTS,afade=t=out:st=33.47:d=0.03[ab];[bb]atrim=start=25.5:end=44,asetpts=PTS-STARTPTS,afade=t=in:d=0.03[bc];[ab][bc]concat=n=2:v=0:a=1[sound]" -map '[v]' -map '[sound]' -c:v libx264 -preset veryfast -threads 4 -crf 17 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 192k -movflags +faststart "$2"
