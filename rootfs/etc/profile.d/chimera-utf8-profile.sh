# UTF-8 session defaults for interactive shells. Preserve explicit user locale choices.
: "${LANG:=C.UTF-8}"
: "${LC_CTYPE:=C.UTF-8}"
export LANG LC_CTYPE
# Arabic is an available UI/command language; direction is selected per active surface.
: "${CHIMERA_UI_LANGUAGE:=ar}"
: "${CHIMERA_UI_DIRECTION:=auto}"
: "${CHIMERA_COMMAND_LANGUAGE:=ar}"
export CHIMERA_UI_LANGUAGE CHIMERA_UI_DIRECTION CHIMERA_COMMAND_LANGUAGE
