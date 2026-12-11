"""Ar roku rakstīti secinājumi par attēliem, ko evaluate.py ieliek atskaitē."""
FILTER_NOTE = ("Astoņi aktīvākie filtri vienai STOP zīmei (gaišs = filtrs reaģē stipri). Filtri 23 un 10 spilgti "
               "iedegas sarkanajā laukumā un paliek tumši uz baltajiem burtiem, tātad reaģē uz krāsu. Filtri 30 un "
               "20 izceļ galvenokārt horizontālās malas (burtu un astoņstūra augšu vai apakšu), bet filtrs 9 "
               "vertikālās malas.")

ERROR_NOTES = {
    "Test/02054.png": "Pāreksponēts 30 px attēls: izsaukuma zīme ar krāsu nobīdi izskatās kā vertikāla josla, "
                      "kas augšā ir dzeltena un apakšā zaļgana, līdzīgi luksofora gaismām.",
    "Test/07330.png": "Ļoti tumšs un izplūdis attēls: cipari gandrīz saplūst ar fonu, un 100 no 120 atšķiras "
                      "tikai ar vidējo ciparu.",
    "Test/02494.png": "Tumšs attēls ar mazu kontrastu: pirmais cipars ir tik blāvs, ka 5 un 3 grūti atšķirt.",
}
