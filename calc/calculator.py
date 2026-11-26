from kivy.app import App
from kivy.uix.widget import Widget
from kivy.properties import ObjectProperty
from kivy.lang import Builder
from kivy.core.window import Window

Window.size = (500,700)

Builder.load_file("calc.kv")

class MyLayout(Widget):         
     def clear(self):
          self.ids.calc_input.text = "0"
     def button_press(self, button):
          signs = ["-","+","/","*","."]
          prior = self.ids.calc_input.text
          #. nın son iteme uzaklığı +-*/dan buyukse . koyabil
          if button in signs:
               if prior[-1] in signs:
                    pass
               else:
                    self.ids.calc_input.text = f"{prior}{button}"  
          else:     
               if prior == "0":
                    self.ids.calc_input.text = ""
                    self.ids.calc_input.text = f"{button}"
               else:
                    self.ids.calc_input.text = f"{prior}{button}"
     def equals(self):
          prior = self.ids.calc_input.text
          self.ids.calc_input.text = str(eval(prior))
     def remove(self):
          prior = self.ids.calc_input.text
          removed = prior[:-1]
          self.ids.calc_input.text = removed
     def pos_neg():
          #complete
          signs = ["-","+","*","/"]
          prior = self.ids.calc_input.text
          if signs in prior[:-(len(prior)-1)]:
               pass
          else:
               if prior[0]=="-":
                    self.ids.calc_input.text = prior[:-(len(prior)-1)]

               else:
                    self.ids.calc_input.text = f"-{prior}"
          



    
class CalculatorApp(App):
    def build(self):
          return MyLayout()

if __name__ == '__main__':
     CalculatorApp().run()
