#!/usr/bin/env nu

let repo_root = ($env.FILE_PWD | path dirname | path expand)
cd $repo_root

print "Verifying the canonical source before fetching frontend assets..."
let source = (python -m generators.kitten2.generate --verify-source-only | complete)
if $source.stdout != "" {
    print $source.stdout
}
if $source.stderr != "" {
    print $source.stderr
}
if $source.exit_code != 0 {
    error make {
        msg: "KittenTTS pilot stopped because canonical source verification failed. No frontend assets were fetched and no eSpeak runtime was provisioned. Restore the verified release asset, manifest, and matching transform report, or run an explicit canonical source build with a runtime that passes the pinned identity checks."
    }
}

print "Fetching and verifying the pinned KittenTTS 2 frontend assets..."
let assets = (python -m generators.kitten2.fetch_assets | complete)
if $assets.stdout != "" {
    print $assets.stdout
}
if $assets.stderr != "" {
    print $assets.stderr
}
if $assets.exit_code != 0 {
    error make {
        msg: "KittenTTS pilot stopped while fetching or verifying pinned frontend assets. No eSpeak runtime was provisioned."
    }
}

print "Generating the deterministic KittenTTS 2 pilot..."
let result = (python -m generators.kitten2.generate | complete)
if $result.stdout != "" {
    print $result.stdout
}
if $result.stderr != "" {
    print $result.stderr
}
if $result.exit_code != 0 {
    error make {
        msg: "KittenTTS pilot stopped during pinned KittenTTS asset or canonical source verification before the native frontend, and did not provision eSpeak. Verify the pinned model assets and restore any missing canonical source asset, manifest, or transform report. Alternatively, run an explicit canonical source build with a runtime that passes the pinned identity checks."
    }
}
