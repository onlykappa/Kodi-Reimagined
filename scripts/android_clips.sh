#!/usr/bin/env bash
# The rig's test videos (made here, nobody's film), in the folder clips. android-rig.yml makes them once and keeps them by this file's hash.
set -e
[ -n "$CLIPS_WITHOUT_APT" ] || for try in 1 2 3; do sudo timeout -k 10 120 sh -c 'apt-get update -qq && apt-get install -y -qq ffmpeg > /dev/null' && break; done
if ! command -v ffmpeg > /dev/null; then      # Ubuntu's servers gave nothing (two rounds were lost that way, 2027-01-01): the whole program out of a Python package, this one file and no other
  echo "apt gave no ffmpeg; taking it from pip"
  echo 'imageio-ffmpeg==0.8.2 --hash=sha256:4749aa8d7c46c0c194373e97d0dba0b8cee66cd1c4fcea84a91ac37d46f79dc1' > ffmpeg-pin.txt
  for try in 1 2 3; do timeout -k 10 120 python3 -m pip install -q --no-deps --only-binary :all: --require-hashes --target "$PWD/ffmpeg-pip" -r ffmpeg-pin.txt && break; done
  mkdir -p ffmpeg-bin
  for file in ffmpeg-pip/imageio_ffmpeg/binaries/ffmpeg-*; do if [ -f "$file" ]; then chmod +x "$file"; ln -sf "$PWD/$file" ffmpeg-bin/ffmpeg; fi; done
  export PATH="$PWD/ffmpeg-bin:$PATH"
fi
ffmpeg -version > ffmpeg-version.txt 2>&1 || { echo "::error::No ffmpeg, neither from apt nor from pip: no test videos. Start the job again."; exit 1; }
head -1 ffmpeg-version.txt
mkdir clips
make() { ffmpeg -v error -f lavfi -i testsrc2=size=1920x1080:rate=24:duration=90 -f lavfi -i sine=frequency=440:duration=90 "$@"; }
make -c:v libx264 -preset veryfast -pix_fmt yuv420p -c:a aac -movflags +faststart clips/h264.mp4
make -c:v libx265 -x265-params log-level=error -preset ultrafast -pix_fmt yuv420p10le -c:a ac3 clips/hevc10.mkv
# the same film with a text subtitle inside it: Kodi cannot give that one out, so on the way to a TV it stays behind (the round `last`)
printf '1\n00:00:01,000 --> 00:01:20,000\nA made-up line\n' > said.srt
ffmpeg -v error -i clips/h264.mp4 -i said.srt -map 0 -map 1 -c copy -c:s mov_text -metadata:s:s:0 language=eng -movflags +faststart clips/subtitle.mp4
# a 16:9 file with a wide picture and black bars inside it (AND-14)
mkdir clips/more
ffmpeg -v error -f lavfi -i testsrc2=size=1920x872:rate=24:duration=180 -f lavfi -i sine=frequency=440:duration=180 -vf pad=1920:1080:0:104 -c:v libx264 -preset veryfast -pix_fmt yuv420p -c:a aac -movflags +faststart clips/more/bars.mp4
mkdir clips/ad
part() { ffmpeg -v error -f lavfi -i "testsrc2=size=1280x720:rate=30:duration=$2,$3" -f lavfi -i "sine=frequency=$4:duration=$2" ${8:-} -c:v libx264 -preset veryfast -pix_fmt yuv420p -g 60 -keyint_min 60 -sc_threshold 0 -c:a aac -ar 48000 -ac 2 -output_ts_offset $5 -f segment -segment_time 2 -segment_format mpegts -segment_format_options "mpegts_start_pid=$6:mpegts_pmt_start_pid=$7" "clips/ad/$1%02d.ts"; }
part show 10 null 440 100 256 4096
part ad 60 negate 880 5000 512 4200
# one live channel, for the test in which its data stands still (live_hiccup)
ffmpeg -v error -f lavfi -i testsrc2=size=1280x720:rate=30:duration=180 -f lavfi -i sine=frequency=440:duration=180 -c:v libx264 -preset ultrafast -pix_fmt yuv420p -g 60 -keyint_min 60 -sc_threshold 0 -c:a aac -ar 48000 -ac 2 -f segment -segment_time 2 -segment_format mpegts clips/ad/feed%03d.ts
# the sound in a playlist of its own, and an ad that has it in both (as AWSN's ads do)
part picture 10 null 440 100 256 4096 '-map 0:v'
part sound 10 null 440 100 256 4096 '-map 1:a'
# an ad with a new picture and a track of notes; its sound stays on the old track (AWSN, 2026-12-24)
head -c 60 /dev/zero | tr '\0' x > note.bin
part notes 60 negate 880 5000 512 4200 '-f data -i note.bin -map 0:v -map 2 -c:d copy'
part tone 60 null 880 5000 256 4096 '-map 1:a'
# an ad whose clock is lower, with sound and picture in their own playlists (Pluto's sports channels, AND-23)
part highpicture 10 null 440 60 256 4096 '-map 0:v'
part highsound 10 null 440 60 256 4096 '-map 1:a'
part lowpicture 60 negate 880 20 256 4096 '-map 0:v'
part lowsound 60 null 880 20 256 4096 '-map 1:a'
python3 - <<'EOF'
from pathlib import Path
lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:3', '#EXT-X-MEDIA-SEQUENCE:0']
for playlist, show, ad in (('channel', 'show', 'ad'), ('picture', 'picture', 'ad'), ('sound', 'sound', 'ad'), ('picture2', 'picture', 'notes'), ('sound2', 'sound', 'tone'),
                           ('picture3', 'highpicture', 'lowpicture'), ('sound3', 'highsound', 'lowsound')):
    out = list(lines)
    for name in (show, ad):
        for path in sorted(Path('clips/ad').glob(name + '[0-9]*.ts')):
            out += ['#EXTINF:2.0,', path.name]
        out += ['#EXT-X-DISCONTINUITY'] if name == show else ['#EXT-X-ENDLIST', '']
    Path('clips/ad/%s.m3u8' % playlist).write_text('\n'.join(out))
for name, end in (('two', ''), ('notes', '2'), ('low', '3')):
    Path('clips/ad/%s.m3u8' % name).write_text('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="Sound",DEFAULT=YES,URI="sound%s.m3u8"\n'
                                               '#EXT-X-STREAM-INF:BANDWIDTH=4000000,AUDIO="sound"\npicture%s.m3u8\n' % (end, end))
EOF
ls -l clips clips/ad | head -20
