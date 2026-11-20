import pytube
from youtube_transcript_api import YouTubeTranscriptApi
from datetime import timedelta

playlist_link = "https://www.youtube.com/watch?v=dLgquj0c5_U&list=PLCC34OHNcOtpz7PJQ7Tv7hqFBP_xDDjqg"
playlist = pytube.Playlist(playlist_link)
ids = []
for video_url in playlist.video_urls:
    ids.append(video_url.split("=")[1])
x = 0 
for i in ids:
    x+=1
    if x<10:
        o = " #"+str(x)
    else:
        o = "#"+str(x)
    srt = YouTubeTranscriptApi.get_transcript(i)
    chunk = 1
    with open(f"kivy{o}.srt", "w+") as f:
        for i in srt:
            beg = "0"+str(timedelta(seconds=float(i["start"])))
            end = "0"+str(timedelta(seconds=float(i["start"])+float(i["duration"])))
            beg = beg[:-3]
            end = end[:-3]
            beg = beg[:-4]+","+beg[-3:]
            end = end[:-4]+","+end[-3:]
            time = beg + " --> " + end
            text = i["text"]
            f.write("{}\n".format(chunk))
            f.write("{}\n".format(time))
            f.write("{}\n".format(text))
            f.write("\n")
            
            chunk+=1
            print(chunk)

                                                                              
    
