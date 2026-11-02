# Диагностика LOWSUFSU (27.10)

## 1. Таблицы: дубли и странные ID
- ability: секций 2030, дублей 0, дублей без регистра 0, нестандартных ID 0
- unit: секций 863, дублей 0, дублей без регистра 0, нестандартных ID 0
- item: секций 769, дублей 1, дублей без регистра 1, нестандартных ID 4
    дубль: '100 + STRx1) (4 сек.) [25% урона в дальнем бою'
    ID: '100 + STRx1) (4 сек.) [25% урона в дальнем бою'
    ID: '100 + STRx1) (4 сек.) [25% урона в дальнем бою'
    ID: '100 + STRx1) (4 сек.) [25% урона в дальнем бою'
    ID: '100 + STRx1) (4 сек.) [25% урона в дальнем бою'
- buff: секций 343, дублей 0, дублей без регистра 0, нестандартных ID 0
- upgrade: секций 6, дублей 0, дублей без регистра 0, нестандартных ID 0
- doodad: секций 144, дублей 0, дублей без регистра 0, нестандартных ID 0
- destructable: секций 38, дублей 0, дублей без регистра 0, нестандартных ID 0

## 2. Декор/разрушаемые: file-пути
- doodad: пустых 0, битый escape 0, нет файла 52
    нет файла: war3mapImported\\Glow.mdl (5 секций)
    нет файла: Abilities\\Spells\\NightElf\\Tranquility\\TranquilityTarget.mdl (4 секций)
    нет файла: Abilities\\Weapons\\FarseerMissile\\FarseerMissile.mdl (2 секций)
    нет файла: Providence Aura Teal.mdl (2 секций)
    нет файла: Abilities\\Spells\\NightElf\\Tranquility\\Tranquility.mdl (2 секций)
    нет файла: war3mapImported\\[zsw]sc2-mineral-field-bravo-1.0edited.mdl (1 секций)
    нет файла: WaterfallFXxx.mdl (1 секций)
    нет файла: Dream_Banner_Long2.mdl (1 секций)
    нет файла: Dream_Banner_Long1.mdl (1 секций)
    нет файла: Dream_Archway.mdl (1 секций)
- destructable: пустых 0, битый escape 0, нет файла 31
    нет файла: SummerSpruce.mdl (3 секций)
    нет файла: NewOak1.mdl (2 секций)
    нет файла: Canopy.mdl (1 секций)
    нет файла: NewBirch1.mdl (1 секций)
    нет файла: NewOak2.mdl (1 секций)
    нет файла: NewBirch2.mdl (1 секций)
    нет файла: El.mdl (1 секций)
    нет файла: Doodads\\LordaeronSummer\\Structures\\BridgeLog\\BridgeLog.mdl (1 секций)
    нет файла: buildings\\other\\ElvenFishVillageBuilding0\\ElvenFishVillageBuilding0.mdl (1 секций)
    нет файла: buildings\\other\\ElvenFishVillageBuilding2\\ElvenFishVillageBuilding2.mdl (1 секций)

## 3. war3map.doo / war3mapUnits.doo
- w3e: 193x193, центр -14336.0/-10240.0, gt=14, ct=2
- doo: записей 5883, файл 294166 байт
- ID вне таблиц/prebuilt: 0 (уникальных 0)
- декор далеко от рельефа (|z-tz|>8): 2200
    'LOsk' x=576 y=5312 z=12.00 tz=83.25 dz=-71.25
    'LOsk' x=576 y=5824 z=0.00 tz=14.75 dz=-14.75
    'NRfs' x=960 y=6720 z=0.00 tz=59.00 dz=-59.00
    'B003' x=2560 y=6464 z=-22.00 tz=0.00 dz=-22.00
    'D00O' x=-563 y=191 z=0.00 tz=-74.00 dz=74.00
    'D00O' x=1355 y=131 z=0.00 tz=-50.25 dz=50.25
    'NOfp' x=1856 y=-5760 z=0.00 tz=-10.00 dz=10.00
    'NWf4' x=-4544 y=-4608 z=0.00 tz=39.25 dz=-39.25
- декор на клиф-клетках: 0, из них z не кратен 2: 0
- units.doo: count=84, файл 9340 байт

## 4. w3e: индексы текстур
- ground tilesets (14): Ydrt Arck Idrt Ysqd Yrtl Zsan Idki Alvd Adrg cVc1 Ygsb Agrd Avin Xwmb
- клеток с индексом вне списка: 971 (индексы: {73: 32, 70: 226, 69: 338, 66: 27, 21: 1, 18: 39, 32: 247, 65: 3, 16: 10, 25: 42, 67: 6})
