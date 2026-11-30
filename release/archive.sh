#!/bin/sh
# Archives an iOS app and exports it for App Store Connect, or uploads it straight to TestFlight.
#   PROJECT=MyGame.xcodeproj SCHEME=MyGame release/archive.sh            - archive, export a signed .ipa to build/release
#   PROJECT=MyGame.xcodeproj SCHEME=MyGame release/archive.sh --upload   - archive and upload to App Store Connect
# Needs a paid Apple Developer team chosen in the target (Signing & Capabilities) and that Apple ID signed in under
# Xcode > Settings > Accounts. The build number is a timestamp, so every upload is higher than the last. The version
# comes from release/VERSION (major.minor.patch); every upload bumps the patch and writes it back, so commit the
# file after an upload. Raise the minor by hand for a bigger step.
set -e
cd "$(dirname "$0")/.."
: "${PROJECT:?set PROJECT to your .xcodeproj}"
: "${SCHEME:?set SCHEME to your app scheme}"
OUT=build/release
BUILD=$(date +%y%m%d%H%M)
DEST=export
[ "$1" = "--upload" ] && DEST=upload
VERSION=$(tr -d ' \n' < release/VERSION)
if [ "$DEST" = upload ]; then
    VERSION=$(echo "$VERSION" | awk -F. '{ printf "%d.%d.%d", $1, $2, $3 + 1 }')
fi
mkdir -p "$OUT"
sed "s/__DESTINATION__/$DEST/" release/ExportOptions.plist > "$OUT/ExportOptions.plist"
xcodebuild -project "$PROJECT" -scheme "$SCHEME" -configuration Release -destination "generic/platform=iOS" \
    -archivePath "$OUT/$SCHEME.xcarchive" -allowProvisioningUpdates \
    CURRENT_PROJECT_VERSION="$BUILD" MARKETING_VERSION="$VERSION" archive
xcodebuild -exportArchive -archivePath "$OUT/$SCHEME.xcarchive" -exportPath "$OUT" \
    -exportOptionsPlist "$OUT/ExportOptions.plist" -allowProvisioningUpdates
[ "$DEST" = upload ] && echo "$VERSION" > release/VERSION
echo "$SCHEME $VERSION ($BUILD): $DEST done"
