// ===== InitCustomTriggers (строки 13077-13088) =====

// ===== InitCustomPlayerSlots (строки 13094-13155) =====

// ===== InitCustomTeams (строки 13157-13278) =====

// ===== InitAllyPriorities (строки 13280-13381) =====

// ===== main (строки 13383-13499) =====

// ===== config (строки 13501-13520) =====

// ===== jasshelper__initstructs7880468 (строки 13559-13562) =====
function jasshelper__initstructs7880468 takes nothing returns nothing
    set st__recept_normalize = CreateTrigger( )
    call TriggerAddCondition( st__recept_normalize, Condition( function sa__recept_normalize ) )
endfunction