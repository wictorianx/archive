from kivy.app import App
from kivy.uix.widget import Widget
from kivy.properties import ObjectProperty
from kivy.lang import Builder
from kivy.clock import Clock

class MyLayout(Widget):
    def count(self):
        global c
        print(self)
        self.ids.main.text = c
        c+=1
               

               
          

c = 0
    
class MyApp(App):
    def build(self):
        print(f"self: {self}")
            
        Clock.schedule_interval(MyLayout.count, .1)
        return MyLayout()
if __name__ == '__main__':
    MyApp().run()
    
