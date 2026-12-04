"""Run from Project Sound/Backend with its virtual environment activated."""
import ast
from pathlib import Path
import shutil
import sys

REPLACEMENTS = {
'complete_playback': '''def complete_playback(user_id, history_id, played_seconds):
    # Compatibility: completed=True now means this playback was listened to.
    user_id = validate_uuid(user_id)
    history_id = validate_uuid(history_id)
    try:
        played_seconds = int(played_seconds)
    except (TypeError, ValueError, OverflowError):
        raise MusicServiceError("Invalid playback duration")

    db = get_db()
    response = (db.table("listening_history").select("*")
                .eq("id", history_id).eq("user_id", user_id)
                .limit(1).execute())
    if not response.data:
        raise MusicServiceError("Playback not found", 404)
    history = response.data[0]
    already_listened = bool(history["completed"])

    if not already_listened:
        started_at = datetime.fromisoformat(
            history["played_at"].replace("Z", "+00:00")
        )
        elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
        if played_seconds < 1 or elapsed < 1:
            raise MusicServiceError("Listen for at least one second")

        # Conditional update makes retries idempotent: one count per playback.
        updated = (db.table("listening_history").update({
            "completed": True,
            "played_seconds": max(1, min(played_seconds, int(elapsed))),
            "completed_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", history_id).eq("user_id", user_id)
          .eq("completed", False).execute())
        already_listened = not bool(updated.data)

    count = get_completed_song_count(user_id, history["session_id"])
    return {
        "success": True,
        "message": "Track listened",
        "already_completed": already_listened,
        "data": {
            "session_id": history["session_id"],
            "completed_songs": count,
            "listened_songs": count,
            "advertisement_required": count > 0 and count % Config.SONGS_PER_AD == 0,
            "songs_per_ad": Config.SONGS_PER_AD
        }
    }
''',
'get_listening_history': '''def get_listening_history(user_id):
    user_id = validate_uuid(user_id)
    response = (get_db().table("listening_history")
        .select("*, songs(id, title, artist, cover_path)")
        .eq("user_id", user_id).eq("completed", True)
        .order("played_at", desc=True).limit(50).execute())
    for item in response.data:
        song = item.get("songs")
        if song:
            song["cover_url"] = get_cover_url(song.pop("cover_path", None))
    return {"success": True, "data": response.data}
'''
}

def patch(source):
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in REPLACEMENTS]
    if len(nodes) != len(REPLACEMENTS) or {n.name for n in nodes} != set(REPLACEMENTS):
        raise RuntimeError('Expected music_service.py functions not found. No files changed.')
    for n in sorted(nodes, key=lambda n: n.lineno, reverse=True):
        if n.decorator_list:
            raise RuntimeError('Unexpected decorated function. No files changed.')
        lines[n.lineno-1:n.end_lineno] = [REPLACEMENTS[n.name]]
    output = ''.join(lines)
    compile(output, 'music_service.py', 'exec')
    return output

def main():
    candidates = [Path.cwd() / 'services/music_service.py', Path.cwd() / 'Backend/services/music_service.py']
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else next((p for p in candidates if p.is_file()), None)
    if target is None or not target.is_file():
        raise SystemExit('Open CMD in Project Sound/Backend, then run this script.')
    original = target.read_text(encoding='utf-8-sig')
    result = patch(original)
    backup = target.with_name('music_service.py.before_listened.bak')
    if not backup.exists():
        shutil.copy2(target, backup)
    target.write_text(result, encoding='utf-8')
    print('LISTENED TRACKING UPDATED:', target)
    print('Backup:', backup)
    print('Restart Flask: python app.py')

if __name__ == '__main__':
    main()
