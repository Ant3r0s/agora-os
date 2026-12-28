import sys,time;sys.path[:0]=[__import__('os').path.expanduser('~/.local/share/taller')]
import habitantes_mundo as m
A=(0,0,1366,768);big=[0,0,1366,768,False];side=[700,82,650,592,False];bar=[307,703,750,56,False]
print('normal',[(round(y),i) for a,b,y,i in m.ledges([side],A)]);print('maximizada, barra escondida: solo el borde de abajo',m.ledges([side,big],A),'cantos',m.walls([side,big],A));print('maximizada, barra fuera',m.ledges([side,big,bar],A))
d=m.Dweller('x','vecino',A);
