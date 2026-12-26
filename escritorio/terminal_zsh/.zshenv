# La terminal de Ágora arranca zsh por aquí para saber cuándo empieza y acaba cada orden.
# Deja todo como estaba y sigue con tu configuración de siempre: no toca ninguno de tus archivos.
if [[ -n ${AGORA_ZDOTDIR+x} ]]; then export ZDOTDIR=$AGORA_ZDOTDIR; else unset ZDOTDIR; fi
unset AGORA_ZDOTDIR
[[ -r ${ZDOTDIR:-$HOME}/.zshenv ]] && source ${ZDOTDIR:-$HOME}/.zshenv
if [[ -o interactive ]]; then
  _agora_red=$AGORA_RED
  _agora_antes() {
    # Lo que borra o pisa se guarda antes. Solo se mira la orden, con los alias ya puestos; nunca se ejecuta aquí.
    if [[ -r $_agora_red && ${3:-$1} =~ '(^|[^[:alnum:]_])(rm|rmdir|unlink|mv|cp|ln|install|truncate|shred|dd|sed|perl|tee|rsync|find|fd|xargs|git|sudo|doas)([^[:alnum:]_]|$)|>' ]]; then
      print -rn -- "${3:-$1}" | /usr/bin/python -I $_agora_red antes $$
    fi
    local dicho=${1[1,400]}
    dicho=${dicho//\\/\\\\}; dicho=${dicho//;/\\s}; dicho=${dicho//$'\n'/\\n}; dicho=${dicho//[[:cntrl:]]/}
    printf '\e]666;vte.ext.agora.orden=%s\e\\\e]666;vte.shell.preexec!\e\\' "$dicho"
  }
  _agora_despues() { printf '\e]666;vte.shell.postexec=%s\e\\\e]666;vte.shell.precmd!\e\\' "$?" }
  autoload -Uz add-zsh-hook
  add-zsh-hook preexec _agora_antes
  add-zsh-hook precmd _agora_despues
  unset AGORA_RED
fi
