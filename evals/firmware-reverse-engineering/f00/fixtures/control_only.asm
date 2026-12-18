; M6: a control programme with no audio path. It counts frames, scans a parameter index and burns time.
; 0x4CCD is the value of the gain coefficient of another fixture; here it is only a delay-loop constant.
        .org 0x0004
start:  MOVE #0x4CCD, R6
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        ADD #1, R7
        MOVE R7, X
        MOVE PARAMSEL, R5
        ADD #1, R5
        AND #7, R5
        MOVE R5, PARAMSEL
        MOVE #0x4CCD, R5
delay:  SUB #1, R5
        BNE delay
        JMP loop
