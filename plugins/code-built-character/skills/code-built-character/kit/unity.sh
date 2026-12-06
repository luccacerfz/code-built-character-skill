#!/bin/zsh
# Unity (URP) studio stills of a built character. Opens the editor, imports out/<character>/*.fbx, renders into
# review/unity/ and quits. Run after ./build.sh. The report lands in unity/report.txt.
#   ./unity.sh [character]        (default: witchdoctor)      UNITY=/path/to/Unity.app to pick an editor
cd "${0:A:h}"
ID=${1:-witchdoctor}
U=${UNITY:-$(ls -d /Applications/Unity/Hub/Editor/6000.*/Unity.app 2>/dev/null | sort | tail -1)}
[ -d "$U" ] || { echo "Unity 6 (URP 17) not found: set UNITY=/path/to/Unity.app"; exit 1; }
rm -f unity/report.txt
[ -f unity/unity.log ] && mv -f unity/unity.log unity/unity.prev.log
# a project without a recorded editor version opens on a blocking "which version?" dialog
mkdir -p unity/ProjectSettings
V=unity/ProjectSettings/ProjectVersion.txt
if ! grep -q "m_EditorVersion: 6000" $V 2>/dev/null; then
  VER=$(basename "$(dirname "$U")")           # .../Editor/6000.x.y/Unity.app -> 6000.x.y
  printf 'm_EditorVersion: %s\n' "$VER" > $V
fi
open -na "$U" --args -projectPath "$PWD/unity" -executeMethod CharacterStudio.Run -character "$ID" -logFile "$PWD/unity/unity.log"
echo "Unity opened; follow unity/report.txt"
