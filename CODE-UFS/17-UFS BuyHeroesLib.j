// ===== BuyHeroes_Act (строки 12385-12511) =====
function BuyHeroes_Act takes nothing returns nothing
    local unit Seller = GetSellingUnit( )
    local unit hero
    local real r0
    local real r1
    local boolean loc_free
    local integer loc_i
    local integer i
    if Seller == gg_unit_n002_0006 or Seller == gg_unit_n000_0005 or Seller == gg_unit_n001_0007 then
        set hero = GetSoldUnit( )
        set r0 = 0.
        set r1 = 0.
        set loc_free = FALSE
        set loc_i = 0

        if Choosed_Mode == 1 then
            loop
                exitwhen loc_free
                set loc_i = GetRandomInt( 1, 10 )
                //1 -10
                set loc_free = not( s__BuyHeroesLib__Is_Loc_Occ[loc_i] )
            endloop
            call SetUnitPositionLoc( hero, s__BuyHeroesLib__Create_Loc[loc_i] )
            //10 областей
            set s__BuyHeroesLib__Is_Loc_Occ[loc_i] = TRUE
        else

            if GetConvertedPlayerId( GetOwningPlayer( hero ) ) < 6 then
                set loc_i = GetRandomInt( 1, 5 )
                call SetUnitPositionLoc( hero, s__BuyHeroesLib__Team_1_Loc[loc_i] )
            else
                set loc_i = GetRandomInt( 1, 5 )
                call SetUnitPositionLoc( hero, s__BuyHeroesLib__Team_2_Loc[loc_i] )
            endif

        endif

        call DamageLib_AddToDamageGroup( hero )

        if Choosed_Pick == 1 or Choosed_Pick == 2 then
            call RemoveUnitFromStock( Seller, GetUnitTypeId( hero ) )
            //не удаляет рипппера!
        endif

        if GetLocalPlayer( ) == GetOwningPlayer( hero ) then
            call SetCameraPosition( GetUnitX( hero ), GetUnitY( hero ) )
            call ClearSelection( )
            call SelectUnit( hero, true )
        endif

        call DisplayTextToForce( bj_FORCE_ALL_PLAYERS, "Игрок " + s__Color_Hex[GetConvertedPlayerId( GetOwningPlayer( hero ) )] + GetPlayerName( GetOwningPlayer( hero ) ) + "|r получил героя: " + GetUnitName( hero ) )
        set s__Hero[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = hero
        set s__Level[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = 1
        call SetPlayerTechMaxAllowed( GetOwningPlayer( hero ) , 'HERO', 0 ) // добавил лимит героев игроку

        if Choosed_Mode == 3 then
            call SetHeroLevel( hero, 100, true )
            set s__Level[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = 100
        endif
        if GetConvertedPlayerId( GetOwningPlayer( hero ) ) < 6 then
            set s__Lvl_Team[1] = s__Lvl_Team[1] + 1
        else
            set s__Lvl_Team[2] = s__Lvl_Team[2] + 1
        endif

        set s__ADSLib_ADS_Enabled[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = FALSE //TRUE было

        call GoPreload( GetUnitTypeId( hero ) )

        if GetUnitTypeId( hero ) == 'HUae' then //Паладин
            set PALS6_m_type[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = 1
            call Energy_AcceptEB( hero )
            if Choosed_Mode == 2 or Choosed_Mode == 3 then
                call UnitRemoveAbility( hero, 'AUbi' )
                call UnitAddAbility( hero, 'AUe9' )
            endif
        endif
        if GetUnitTypeId( hero ) == 'HUah' then // Исщадье тьмы
            call TriggerRegisterUnitEvent( DRASp2Lib_Trg, hero, EVENT_UNIT_DAMAGED )
        endif

        if GetUnitTypeId( hero ) == 'EUae' then //Мрак
            set MRAS6_Unit = hero //
            if Choosed_Mode == 2 or Choosed_Mode == 3 then
                call UnitRemoveAbility( hero, 'AUcx' )
                call UnitAddAbility( hero, 'AUfc' )
            endif
        endif

        if GetUnitTypeId( hero ) == 'OUaa' then //Гладиатор
        endif
        if GetUnitTypeId( hero ) == 'OUab' then // Шаман земли
            if Choosed_Mode == 2 or Choosed_Mode == 3 then
                call UnitRemoveAbility( hero, 'AUd5' )
                call UnitAddAbility( hero, 'AUd1' )
            endif
        endif
        if GetUnitTypeId( hero ) == 'NUbl' then // Громовержец
            if Choosed_Mode == 2 or Choosed_Mode == 3 then
                call UnitRemoveAbility( hero, 'AUeb' )
                call UnitAddAbility( hero, 'AUfe' )
            endif
        endif
        if GetUnitTypeId( hero ) == 'NUbm' then //Убийца
            call SetUnitVertexColor( hero, 100, 200, 100, 255 )
        endif
        if GetUnitTypeId( hero ) == 'HUad' then //Ткач льда
            call TriggerRegisterUnitEvent( TKLS4_Trg, hero, EVENT_UNIT_DAMAGED )
        endif
        //задать иконки героев 11 героев
        set i = 1
        loop
            exitwhen( i > 11 )
            if GetUnitTypeId( hero ) == s__Hero_Raw[i]then
                set s__Is_Hero_Bought[i] = TRUE
                set s__Hero_Icon_A[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = s__Hero_Ic_A[i]
                set s__Hero_Icon_D[GetConvertedPlayerId( GetOwningPlayer( hero ) )] = s__Hero_Ic_D[i]
            endif
            set i = i + 1
        endloop
        call RemoveUnit( s__Circle[GetConvertedPlayerId( GetOwningPlayer( hero ) )] )

        set hero = null
    endif
    // 05.09: anti-leak (obnulenie lokalov)
    set Seller = null
endfunction

// ===== BuyHeroesLib__L (строки 12513-12534) =====
function BuyHeroesLib__L takes nothing returns nothing
    set s__BuyHeroesLib__Create_Loc[1] = Location( 15411.0, 1742.0 )
    set s__BuyHeroesLib__Create_Loc[2] = Location( 13051.0, 1849.0 )
    set s__BuyHeroesLib__Create_Loc[3] = Location( 11897.0, 1136.0 )
    set s__BuyHeroesLib__Create_Loc[4] = Location( 11534.0, -178.0 )
    set s__BuyHeroesLib__Create_Loc[5] = Location( 11119.0, -1019.0 )
    set s__BuyHeroesLib__Create_Loc[6] = Location( 14852.0, -1417.0 )
    set s__BuyHeroesLib__Create_Loc[7] = Location( 14524.0, 191.0 )
    set s__BuyHeroesLib__Create_Loc[8] = Location( 14524.0, -345.0 )
    set s__BuyHeroesLib__Create_Loc[9] = Location( 13545.0, -1194.0 )
    set s__BuyHeroesLib__Create_Loc[10] = Location( 12878.0, 701.0 )
    set s__BuyHeroesLib__Team_1_Loc[1] = Location( 11767.0, 1001.0 )
    set s__BuyHeroesLib__Team_1_Loc[2] = Location( 12997.0, 1736.0 )
    set s__BuyHeroesLib__Team_1_Loc[3] = Location( 11888.0, -785.0 )
    set s__BuyHeroesLib__Team_1_Loc[4] = Location( 11305.0, -1711.0 )
    set s__BuyHeroesLib__Team_1_Loc[5] = Location( 10726.0, 1380.0 )
    set s__BuyHeroesLib__Team_2_Loc[1] = Location( 13818.0, -473.0 )
    set s__BuyHeroesLib__Team_2_Loc[2] = Location( 15396.0, -187.0 )
    set s__BuyHeroesLib__Team_2_Loc[3] = Location( 15458.0, 1771.0 )
    set s__BuyHeroesLib__Team_2_Loc[4] = Location( 15034.0, -2061.0 )
    set s__BuyHeroesLib__Team_2_Loc[5] = Location( 13525.0, -1488.0 )
endfunction

// ===== BuyHeroesLib__BuyHeroesLib_Init (строки 12536-12547) =====
function BuyHeroesLib__BuyHeroesLib_Init takes nothing returns nothing
    local trigger BuyHeroes_Trg = CreateTrigger( )
    local trigger Load
    call TriggerRegisterPlayerUnitEvent( BuyHeroes_Trg, Player( 15 ), EVENT_PLAYER_UNIT_SELL, null )
    call TriggerAddAction( BuyHeroes_Trg, function BuyHeroes_Act )
    set Load = CreateTrigger( )
    call TriggerRegisterTimerEvent( Load, 0.01, FALSE )
    call TriggerAddAction( Load, function BuyHeroesLib__L )
    // 05.09: anti-leak (obnulenie lokalov)
    set BuyHeroes_Trg = null
    set Load = null
endfunction