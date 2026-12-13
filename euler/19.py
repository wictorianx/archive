def allocateDay (add):
        global days
        global day
        if day + add < 7:
                day = days[day + add]
        else:
                day = days[day + add - 6]
global days
days = [0,1,2,3,4,5,6]
global day
day = days[0]
sundays = 0
bonus = [4,5,6]
for i in range(100):
        "a = i+1"
        if i % 4 == 0:
                add = 2
        else:
                add = 1
        allocateDay(add)
        if day in bonus:
                sundays += 5
        else:
                sundays += 4
print(sundays)
