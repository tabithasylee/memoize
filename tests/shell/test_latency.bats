#!/usr/bin/env bats
load helpers/setup

teardown() {
    stop_socket_receiver
}

@test "precmd completes in under 50ms with no socket" {
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='/tmp/memoize-nonexistent-latency-$$.sock'
        _memoize_preexec 'echo hello'
        start=\$EPOCHREALTIME
        _memoize_precmd
        end=\$EPOCHREALTIME
        elapsed=\$(printf '%.0f' \"\$(( (end - start) * 1000 ))\")
        echo \"elapsed_ms=\$elapsed\"
        (( elapsed < 50 ))
    "
    [ "$status" -eq 0 ]
    [[ "$output" == *"elapsed_ms="* ]]
}

@test "precmd completes in under 50ms with active socket" {
    start_socket_receiver
    run zsh -c "
        source '$MEMOIZE_PLUGIN'
        MEMOIZE_SOCK='$MEMOIZE_SOCK'
        _memoize_preexec 'echo hello'
        start=\$EPOCHREALTIME
        _memoize_precmd
        end=\$EPOCHREALTIME
        elapsed=\$(printf '%.0f' \"\$(( (end - start) * 1000 ))\")
        echo \"elapsed_ms=\$elapsed\"
        (( elapsed < 50 ))
    "
    [ "$status" -eq 0 ]
    [[ "$output" == *"elapsed_ms="* ]]
}
