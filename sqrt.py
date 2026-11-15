points = [(1,2),(3,2),(5,2),(1,5),(5,5)]

max_i = 0
min_i = 0

max_val = 0
min_val = 10000000000000000000

index = -1
for i in points:
    index +=1
    val = i[0]+i[1]
    if val > max_val:
        max_val = val
        max_i = index
    elif val < min_val:
        min_val = val
        min_i = index

ok = True

x = [points[max_i][0],points[min_i][0]]
x.sort()
y = [points[max_i][1],points[min_i][1]]
y.sort()

minX = x[0]
maxX = x[1]
minY = y[0]
maxY = y[1]

for i in points:
    i_x = i[0]
    i_y = i[1]

    if minX <= i_x and i_x <= maxX:
        pass
    else:
        ok = False
        break
    if minY <= i_y and i_y <= maxY:
        pass
    else:
        ok = False
        break


print(ok)
