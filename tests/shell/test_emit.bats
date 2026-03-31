#!/usr/bin/env bats
load helpers/setup

setup() {
    start_socket_receiver
}

teardown() {
    stop_socket_receiver
}

@test "command event arrives on socket after preexec+precmd cycle" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'echo hello'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"type":"command"'* ]]
}

@test "command event JSON contains cwd field" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'ls'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"cwd":'* ]]
}

@test "command event JSON contains exit_code field" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'ls'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"exit_code":'* ]]
}

@test "command event JSON contains duration_ms field" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'ls'
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"duration_ms":'* ]]
}

@test "blank Enter produces no socket output" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        # precmd without preexec (blank Enter scenario)
        _memoize_precmd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ -z "$output" ]]
}
