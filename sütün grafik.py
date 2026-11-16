from pytube import Playlist, YouTube, Channel
import matplotlib.pyplot as plt

#year view count
#year video count

class Year:
  def __init__(self, name, views, videocount):
    self.name = name
    self.views = views
    self.videocount = videocount
link = "https://www.youtube.com/watch?v=phV8GqKPXLo&list=PLhpi7wXTY-5w4I8XxD9P1tCMJOMLfcVdM"
def main(mod,link):
  channel = "channel"
  playlist = "playlist"

  if mod == channel:
    x = Channel(link)
  elif playlist:
    x = Playlist(link)
    
  #video count, view count, year
  yearsPassed = []
  years = []
  for video in x.videos:
    year = str(video.publish_date.year)
    print(year)
    if year not in yearsPassed:
      yearsPassed.append(year)
      years.append(Year(year,video.views,1))
    else:
      years[len(years)-1].views += video.views
      years[len(years)-1].videocount += 1
  
    

      

  for y in years:
    print(y.name,y.views,y.videocount)

    
    

  

  #ax = plt.subplots()
  
  #plt.show()
main("channel","https://www.youtube.com/c/ERL%C4%B0K61")
