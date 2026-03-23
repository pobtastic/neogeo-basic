10 REM Sprite bounce demo
20 CLS
30 PRINT 13, 1, "SPRITE DEMO - BOUNCE!"

REM Set up palette 1: transparent, white, grey
40 PALETTE 1, 0, 0x8000
50 PALETTE 1, 1, 0x0FFF
60 PALETTE 1, 2, 0x0555

REM Sprite 0: smiley face
70 LET X = 80
80 LET Y = 80
90 LET DX = 3
100 LET DY = 2

REM Sprite 1: block chaser
110 LET X2 = 200
120 LET Y2 = 150
130 LET DX2 = -2
140 LET DY2 = 3

200 WAIT

REM Move sprite 0 (smiley)
210 LET X = X + DX
220 LET Y = Y + DY
230 IF X > 288 THEN LET DX = -3
240 IF X < 1 THEN LET DX = 3
250 IF Y > 192 THEN LET DY = -2
260 IF Y < 1 THEN LET DY = 2

REM Move sprite 1 (block)
270 LET X2 = X2 + DX2
280 LET Y2 = Y2 + DY2
290 IF X2 > 288 THEN LET DX2 = -2
300 IF X2 < 1 THEN LET DX2 = 2
310 IF Y2 > 192 THEN LET DY2 = -3
320 IF Y2 < 1 THEN LET DY2 = 3

REM Draw sprites (tile 1 = smiley, tile 2 = block, palette 1)
330 SPRITE 0, X, Y, 1, 1
340 SPRITE 1, X2, Y2, 2, 1

350 GOTO 200
