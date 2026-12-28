from mutagen.mp3 import MP3
import mutagen
#import pygame
from tkinter import *
from tkinter import filedialog
import os
import time
from tkinter import ttk as ttk
import pickle


#pygame.mixer.pre_init(100000)

global directory
global paused
global active
global files
global playlist

playlist = []
paused = False
files = {}
directory = "D:\Downloads\Hasenat\Gizsiz Efecast"
root = Tk()
frameL = Frame(root)
frameL.pack()
frameC = Frame(root)
frameC.pack()
root.title('Audio Player')
root.iconbitmap("hnet.com-image.ico")
root.geometry("500x400")
#pygame.mixer.init(100000)
file2= "009cuzmeal.mp3"
file = "008cuzmeal.mp3"
song_box = Listbox(frameL, bg="black",fg="white", width =60)
song_box.pack()
song_box.insert(END, file)
song_box.insert(END, file2)

def play():
    try:
        global paused
        global active
        file = song_box.get(ACTIVE)
        active = file
        #pygame.mixer.music.load(file)
        #pygame.mixer.music.play(loops=0)
        paused = False
        getTime()
        slider.config(value=0)
        statusBar.config(text = "")
    except:
        pass
play()

def pause(is_paused):
    global paused
    paused = is_paused
    if paused:
        pygame.mixer.music.unpause()
        paused = False
    else:
        pygame.mixer.music.pause()
        paused =  True
def choose_directory():
    global directory
    directory = filedialog.askdirectory(title = "Choose Directory")
    refresh()
my_button = Button(frameC, text="Play", font=("Helvetica", 16), command=play)
my_button.grid(row = 0, column = 0)
def refresh():
    global files
    global playlist
    for i in os.listdir(directory):
        song_box.insert(END, directory+i)
        if directory+i not in files:
            files.update({directory+i : ""})
            playlist.append(directory+i)
def open_files():
    global files
    global playlist
    a = filedialog.askopenfilenames(title="Choose Files")
    for i in a:
        song_box.insert(END, i)
        if i not in files:
            files.update({i: ""})
            playlist.append(i)
pause_button = Button(frameC, text="Pause", font = ("Helvetica",16), command = lambda: pause(paused))
pause_button.grid(row = 0, column = 2)
my_menu = Menu(root)
root.config(menu=my_menu)
choose_directory_menu = Menu(my_menu)
add_files = Menu(my_menu)
my_menu.add_cascade(label = "Add Directory", menu = choose_directory_menu)
choose_directory_menu.add_command(label = "Choose Directory", command= choose_directory)
my_menu.add_cascade(label = "Add Files", menu = add_files)
add_files.add_command(label = "Open Fİles", command= open_files)
def autoplay():
    global files
    global playlist
    deleteFile()
    song_box.selection_set(next, last=None)
    if playlist[playlist.index(song_box.curselection())] in files:
        play(song_box.get(next))
song_box.selection_set(0, last=None)
def deleteFile():
    global files
    global playlist
    "files.pop(song_box.ANCHOR)"
    files.pop(playlist[playlist.index(song_box.curselection())])
    del(playlist[playlist.index(song_box.curselection())])
    song_box.delete(song_box.curselection())
delete_file=Menu(my_menu)
my_menu.add_cascade(label = "Delete files", menu = delete_file)
delete_file.add_command(label = "Delete file", command = deleteFile)
def getTime():
    ctime = pygame.mixer.music.get_pos()/1000
    f = MP3(active)
    global fl
    fl = f.info.length
    ccv = time.strftime("%H:%M:%S", time.gmtime(fl))
    ctime+=1
    if int(slider.get()) == int(fl):
        pass
    elif int(slider.get()) == int(ctime):
        sliderPos = int(fl)
        slider.config(to=sliderPos, value=int(ctime))
        global paused
        paused = False
    else:
        sliderPos = int(fl)
        slider.config(to=sliderPos, value=int(slider.get()))
        ffl = time.strftime("%H:%M:%S", time.gmtime(int(slider.get())))
        statusBar.config(text = str(ffl)+" / "+str(ccv))
        sliderTime = int(slider.get()) + 1
        slider.config(value = sliderTime)
        lSlider.config(text = ffl)
    if not pygame.mixer.music.get_busy:
        autoplay()
    slider.config(to=fl)
    statusBar.after(1000, getTime)
statusBar = Label(root, text="", bd=1, relief=GROOVE, anchor=E)
statusBar.pack(fill=X, side=BOTTOM)
lSlider = Label(root, text = "0")
def slide(x):
    file = song_box.get(ACTIVE)
    pygame.mixer.music.load(file)
    pygame.mixer.music.play(loops=0, start=int(slider.get()))
slider = ttk.Scale(root, from_= 0, to=100, orient = HORIZONTAL, value = 0, command = slide,length = 360)
slider.pack()
lSlider.pack()
getTime()
def upload():
    fh = open("app locations.pkl", "w+")






















































































































































root.mainloop()