import easygui
import os
from tkinter import *
from tkinter import filedialog
"""disk = "h"
disks = []
while(disk!= "a"):
	disk = input("enter your disks, press a when you are done.")
	disks.append(disk)
"""
root = Tk()
root.title('Audio booker')
root.iconbitmap("hnet.com-image.ico")
root.geometry("500x400")


frameL = Frame(root)
file_box = Listbox(frameL, bg="black",fg="white", width =60)
file_box.pack()

"""disks.pop()
for t in disks:
        for i in os.listdir(t):
                file_box.insert(END, t+i)
"""
file = easygui.fileopenbox()
