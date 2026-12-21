#!/usr/bin/env python3
"""Prepare official app identity and signing only in the isolated QA worktree."""
from pathlib import Path
import sys

project = Path(sys.argv[1])
mode = sys.argv[2]
p = project / 'app/build.gradle.kts'
s = p.read_text()
old = 'applicationId = "de.epimediahub.app.vpnbeta"'
new = 'applicationId = "de.epimediahub.app"'
assert s.count('namespace = "de.epimediahub.app"') == 1, 'Unexpected namespace'
assert s.count('minSdk = 25') == 1, 'Unexpected minSdk'
if mode == 'identity':
    assert s.count('versionName = "2.0.0"') == 1
    assert s.count(old) == 1 and new not in s, 'Unexpected app identity'
    assert s.count('versionCode = 2000') == 1, 'Unexpected source version code'
    p.write_text(s.replace(old, new, 1).replace('versionCode = 2000','versionCode = 2007',1).replace('versionName = "2.0.0"','versionName = "2.0.2"',1))
    print('Official test package de.epimediahub.app; 2.0.2 / 2007; API 25')
elif mode == 'signing':
    assert s.count('versionCode = 2007') == 1 and s.count('versionName = "2.0.2"') == 1, 'Unexpected test version code'
    assert s.count(new) == 1 and old not in s, 'Official package identity missing'
    assert 'signingConfigs {' not in s and 'signingConfig = ' not in s, 'Unexpected existing signing configuration'
    anchor = 'android {\n'
    assert s.count(anchor) >= 1, 'Android DSL missing'
    signing = '''    signingConfigs {
        create("release") {
            storeFile = file(System.getenv("ANDROID_KEYSTORE_PATH"))
            storePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD")
            keyAlias = "epimediahub"
            keyPassword = System.getenv("ANDROID_KEYSTORE_PASSWORD")
        }
    }
    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("release")
        }
    }

'''
    p.write_text(s.replace(anchor, anchor + signing, 1))
    print('Official signing configuration attached to isolated release build')
else:
    raise SystemExit('Unknown preparation step')
