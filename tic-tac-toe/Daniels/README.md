# Daniels Tactical bot

Turnīrs šo botu automātiski ielasa no `tic-tac-toe/Daniels/bot.py`.

Bots atbalsta visas turnīra funkcijas: `get_move`, `swap2_propose`, `swap2_respond` un `swap2_final_choice`. Pamatspēlē tas vispirms meklē tūlītēju uzvaru un bloķē pretinieka tūlītēju uzvaru, pēc tam vērtē tuvumā esošos gājienus un to taktiskās atbildes. Swap2 atklātnē tas piedāvā centrētu sākuma pozīciju, novērtē krāsu līdzsvaru un vajadzības gadījumā izvieto abas papildu figūras.

Modulim nav vajadzīgas papildu bibliotēkas. Funkcijas kopē ievades laukumu un to tieši nemaina; importēšana nesāk spēli vai GUI.
