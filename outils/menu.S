; Menu a 11 films, code place dans la courbe inutilisee 0x3f542c. ARC600, appels du firmware : r0-r12 libres, r13+ preserves
        .cpu arc600
        .text
        .global _start
_start:
; --- appele a la place de 0x11a368 depuis le menu : r0 = valeur choisie (16..26 = film 1..11)
setfilm:
        push_s  blink
        push_s  r13
        mov_s   r13,0
        cmp_s   r0,16
        blo     1f
        sub     r13,r0,15
        mov_s   r0,0
1:      push_s  r0
        mov     r1,FILM
        stb_s   r13,[r1,0]
        mov_s   r0,r13
        bl      apply
        pop_s   r0
        pop_s   r13
        pop_s   blink
        b       COLSET
; --- appele a la place de 0x11a408 (element coche dans la liste)
        .balign 4
getfilm:
        mov     r1,FILM
        ldb_s   r0,[r1,0]
        cmp_s   r0,0
        beq     1f
        add     r0,r0,15
        j_s     [blink]
1:      b       COLGET
; --- appele a 0x1395bc a la place de "mov r14,392" (nom affiche dans le menu principal)
        .balign 4
namefilm:
        mov     r1,FILM
        ldb_s   r0,[r1,0]
        mov     r14,392
        cmp_s   r0,0
        beq     1f
        mov     r2,LIST+8               ; pointeur du nom dans la fiche n (28 octets)
        asl     r3,r0,5
        asl     r0,r0,2
        sub     r3,r3,r0
        ld      r14,[r2,r3]
1:      j_s     [blink]
; --- somme de controle (adresse, octets) sur 24 bits
        .balign 4
sum:
        mov_s   r2,0
        add_s   r1,r1,r0
1:      cmp_s   r0,r1
        bhs     2f
        ld      r3,[r0,0]
        add     r0,r0,4
        lsr     r12,r2,31
        asl     r2,r2,1
        or      r2,r2,r12
        add     r2,r2,r3
        b       1b
2:      lsr     r3,r2,19                ; 24 bits : l'interpreteur compare en virgule flottante
        xor     r2,r2,r3
        asl     r2,r2,8
        lsr     r0,r2,8
        j_s     [blink]
; --- copie r2 mots de r1 vers r0
        .balign 4
copy:
1:      ld      r3,[r1,0]
        add     r1,r1,4
        st      r3,[r0,0]
        add     r0,r0,4
        sub.f   r2,r2,1
        bne     1b
        j_s     [blink]
; --- fabrique la 2e liste (fiches de 20 octets, choix par gauche/droite) depuis la 1re
        .balign 4
mklist:
        mov     r1,LIST
        mov     r2,LIST1
        mov     r3,16
        mov     r4,0
1:      ld      r0,[r1,8]
        st      r4,[r2,0]
        st      r4,[r2,4]
        st      r0,[r2,8]
        ld      r0,[r1,16]
        st      r4,[r2,16]
        st      r0,[r2,12]
        add     r1,r1,28
        add     r2,r2,20
        sub.f   r3,r3,1
        bne     1b
        j_s     [blink]
; --- applique le film r0 (0 = couleurs d'origine)
        .balign 4
apply:
        push_s  blink
        push_s  r13
        push_s  r14
        push_s  r15
        mov_s   r13,r0
        mov     r1,INIT
        ldb_s   r2,[r1,0]
        cmp_s   r2,0
        bne     1f
        mov_s   r2,1
        stb_s   r2,[r1,0]
        mov     r0,BAKC                 ; premiere fois : garder la courbe et les matrices d'origine
        mov     r1,0x3f441c
        mov     r2,512
        bl      copy
        mov     r0,BAKM
        mov     r1,0x3f1278
        mov     r2,96
        bl      copy
1:      cmp_s   r13,0
        bne     film
        mov     r0,0x3f441c
        mov     r1,BAKC
        mov     r2,512
        bl      copy
        mov     r0,0x3f1278
        mov     r1,BAKM
        mov     r2,96
        bl      copy
        mov     r0,0x3f5c34
        b       fin
film:
        sub     r13,r13,1
        asl     r13,r13,6
        add     r13,r13,FILMS           ; R 9 x s16 (Q12), puis 45 noeuds u8
; courbe
        add     r0,r13,18
        mov     r1,0x3f441c
        mov     r2,SEGS
seg:    ldb     r3,[r2,0]               ; log2 de la longueur
        ldb     r12,[r2,1]              ; nombre de segments
        add     r2,r2,2
        cmp     r12,0
        beq     mats
s2:     ldb     r4,[r0,0]
        ldb     r5,[r0,1]
        add     r0,r0,1
        sub     r5,r5,r4
        asl     r6,r4,r3
        mov     r7,1
        asl     r7,r7,r3                ; longueur
        lsr     r8,r7,1
        add     r6,r6,r8
s3:     lsr     r9,r6,r3
        stw     r9,[r1,0]
        add     r1,r1,2
        add     r6,r6,r5
        sub.f   r7,r7,1
        bne     s3
        sub.f   r12,r12,1
        bne     s2
        b       seg
; matrices : N[r][c] = (somme R[r][k] * (M[k][c] >> 2) + 512) >> 10
mats:   mov     r14,BAKM
        mov     r15,0x3f1278
        mov     r0,8
m1:     mov     r1,r13                  ; ligne de R
        mov     r2,3
m2:     mov     r3,3                    ; colonne
m3:     mov     r12,512
        mov     r4,3
        mov     r5,r1
        mov     r6,r14
m4:     ldw.x   r7,[r5,0]
        add     r5,r5,2
        ld      r8,[r6,0]
        add     r6,r6,16
        asr     r8,r8,2
m5:     btst    r8,0
        add.ne  r12,r12,r7
        asl     r7,r7,1
        lsr.f   r8,r8,1
        bne     m5
        sub.f   r4,r4,1
        bne     m4
        asr     r12,r12,10
        st      r12,[r15,0]
        add     r15,r15,4
        add     r14,r14,4
        sub.f   r3,r3,1
        bne     m3
        add     r15,r15,4               ; la 4e colonne reste celle d'origine
        sub     r14,r14,12
        add     r1,r1,6
        sub.f   r2,r2,1
        bne     m2
        add     r14,r14,48
        sub.f   r0,r0,1
        bne     m1
        mov     r0,0x3f441c
fin:    mov     r1,0x48c054             ; courbe utilisee a ISO 800 et plus
        st      r0,[r1,0]
        mov     r0,0x3f441c
        mov     r1,2048
        bl      FLUSH                ; vider le cache vers la memoire
        mov     r0,0x3f1278
        mov     r1,384
        bl      FLUSH
        pop_s   r15
        pop_s   r14
        pop_s   r13
        pop_s   blink
        j_s     [blink]
        .balign 4
_end:
