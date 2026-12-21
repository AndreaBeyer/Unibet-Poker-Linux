#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
pkg=unibet-poker-linux
version=$(./"$pkg" --version)
test "$version" = "$(sed -n 's/^Version: //p' packaging/control)"
install -Dm644 packaging/control "$stage/DEBIAN/control"
install -Dm755 "$pkg" "$stage/usr/bin/$pkg"
install -Dm644 "packaging/$pkg.desktop" "$stage/usr/share/applications/$pkg.desktop"
install -Dm644 "packaging/$pkg.svg" "$stage/usr/share/icons/hicolor/scalable/apps/$pkg.svg"
install -Dm644 LICENSE "$stage/usr/share/doc/$pkg/copyright"
mkdir -p dist
dpkg-deb --root-owner-group --build "$stage" "dist/${pkg}_${version}_amd64.deb"
