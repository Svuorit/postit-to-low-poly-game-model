# TestFlight builds from the command line

`archive.sh` archives your app, then exports it or uploads it to App Store Connect, in one command. Claude can run
it for you once signing works.

```bash
PROJECT=MyGame.xcodeproj SCHEME=MyGame release/archive.sh --upload
```

- **Build numbers** are timestamps (`yymmddHHMM`), so every upload is higher than the last and you never edit one.
- **Versions** come from `release/VERSION`. Every upload bumps the patch (0.2.4 → 0.2.5). Commit the file after.
- **Tester notes** go in `release/notes/<version>.txt`, written at upload time. Without an App Store Connect API
  key, paste them into TestFlight yourself.

## Things that went wrong once

- **"Failed to Use Accounts"** from `xcodebuild -exportArchive` came right after joining the paid Developer
  Program. Xcode still had the account saved as a Personal Team. Open Xcode, let it refresh the account until the
  team shows as paid, then try again.
- **Builds marked "TestFlight Internal Only"** can't go to external testers. Xcode's Organizer offers this as an
  upload option. Pick App Store Connect instead, or use this script, which always does.
- **External testers need Beta App Review once** for the first build of a version. After that, new builds reach
  them within minutes.

## Cadence

Each upload notifies every tester. Six builds in two days meant nobody played any of them properly, and feedback
couldn't be tied to a version. Bundle changes into fewer builds, each with one clear "try this" in its notes. For
quick checks between builds, run from Xcode on your own phone.
