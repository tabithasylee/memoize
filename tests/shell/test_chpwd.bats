#!/usr/bin/env bats
load helpers/setup

setup() {
    start_socket_receiver
}

teardown() {
    stop_socket_receiver
}

@test "chpwd event arrives on socket after directory change" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_chpwd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"type":"chpwd"'* ]]
}

@test "chpwd event contains cwd field" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_chpwd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"cwd":'* ]]
}

@test "chpwd event contains prev_cwd field" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_chpwd
    "
    sleep 0.2
    output="$(read_socket_output)"
    [[ "$output" == *'"prev_cwd":'* ]]
}
