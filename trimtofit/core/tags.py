"""Read and write tags (title, artist, ...) and cover art for MP3, FLAC, M4A and OGG files."""
import base64
from pathlib import Path

FIELDS = ["title", "artist", "album", "albumartist", "date", "genre", "tracknumber", "comment"]
LABELS = {"title": "Title", "artist": "Artist", "album": "Album", "albumartist": "Album artist",
          "date": "Year", "genre": "Genre", "tracknumber": "Track", "comment": "Comment"}
SUPPORTED = {".mp3", ".flac", ".m4a", ".mp4", ".ogg", ".opus"}

# MP4 atoms for each field
_MP4 = {"title": "\xa9nam", "artist": "\xa9ART", "album": "\xa9alb", "albumartist": "aART",
        "date": "\xa9day", "genre": "\xa9gen", "comment": "\xa9cmt"}
# ID3 frames for each field
_ID3 = {"title": "TIT2", "artist": "TPE1", "album": "TALB", "albumartist": "TPE2",
        "date": "TDRC", "genre": "TCON", "tracknumber": "TRCK"}


def _kind(path):
    ext = Path(path).suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError("Tags can be edited in MP3, FLAC, M4A and OGG files.")
    return {".mp4": ".m4a", ".opus": ".ogg"}.get(ext, ext)


def _open(path):
    import mutagen
    kind = _kind(path)
    if kind == ".mp3":
        from mutagen.id3 import ID3, ID3NoHeaderError
        try:
            return kind, ID3(path)
        except ID3NoHeaderError:
            return kind, ID3()
    audio = mutagen.File(path)
    if audio is None:
        raise ValueError(f"{Path(path).name} is not a readable audio file.")
    if audio.tags is None:
        audio.add_tags()
    return kind, audio


def read_tags(path):
    """{field: text} for every field in FIELDS ('' when not set)."""
    kind, tags = _open(path)
    out = {f: "" for f in FIELDS}
    if kind == ".mp3":
        for field, frame in _ID3.items():
            if frame in tags:
                out[field] = str(tags[frame].text[0]) if tags[frame].text else ""
        comments = tags.getall("COMM")
        if comments:
            out["comment"] = str(comments[0].text[0]) if comments[0].text else ""
    elif kind == ".m4a":
        t = tags.tags
        for field, atom in _MP4.items():
            if atom in t and t[atom]:
                out[field] = str(t[atom][0])
        if "trkn" in t and t["trkn"]:
            num, total = t["trkn"][0]
            out["tracknumber"] = f"{num}/{total}" if total else str(num)
    else:   # FLAC and OGG use Vorbis comments
        t = tags.tags
        for field in FIELDS:
            values = t.get(field) or t.get(field.upper())
            if values:
                out[field] = str(values[0])
    return out


def write_tags(path, values):
    """Set the given fields. Empty strings remove the field. Other fields are kept."""
    kind, tags = _open(path)
    if kind == ".mp3":
        from mutagen.id3 import COMM, Frames
        for field, frame in _ID3.items():
            if field not in values:
                continue
            tags.delall(frame)
            if values[field]:
                tags.add(Frames[frame](encoding=3, text=[values[field]]))
        if "comment" in values:
            tags.delall("COMM")
            if values["comment"]:
                tags.add(COMM(encoding=3, lang="eng", desc="", text=[values["comment"]]))
        tags.save(path, v2_version=3)
    elif kind == ".m4a":
        t = tags.tags
        for field, atom in _MP4.items():
            if field in values:
                if values[field]:
                    t[atom] = [values[field]]
                else:
                    t.pop(atom, None)
        if "tracknumber" in values:
            text = values["tracknumber"].strip()
            if text:
                num, _, total = text.partition("/")
                try:
                    t["trkn"] = [(int(num), int(total) if total else 0)]
                except ValueError:
                    raise ValueError("Track must be a number, like 3 or 3/12.")
            else:
                t.pop("trkn", None)
        tags.save()
    else:
        t = tags.tags
        for field in FIELDS:
            if field in values:
                for key in (field, field.upper()):
                    if key in t:
                        del t[key]
                if values[field]:
                    t[field] = [values[field]]
        tags.save()


def read_cover(path):
    """(image bytes, mime type) or None."""
    kind, tags = _open(path)
    if kind == ".mp3":
        pics = tags.getall("APIC")
        return (pics[0].data, pics[0].mime) if pics else None
    if kind == ".m4a":
        covers = tags.tags.get("covr")
        if covers:
            from mutagen.mp4 import MP4Cover
            mime = "image/png" if covers[0].imageformat == MP4Cover.FORMAT_PNG else "image/jpeg"
            return bytes(covers[0]), mime
        return None
    if kind == ".flac":
        return (tags.pictures[0].data, tags.pictures[0].mime) if tags.pictures else None
    pics = tags.tags.get("metadata_block_picture") or []
    if pics:
        from mutagen.flac import Picture
        pic = Picture(base64.b64decode(pics[0]))
        return pic.data, pic.mime
    return None


def _image(image_path):
    data = Path(image_path).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return data, "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return data, "image/jpeg"
    raise ValueError("Choose a JPEG or PNG picture for the cover.")


def set_cover(path, image_path=None):
    """Replace the cover with a JPEG/PNG file, or remove it when image_path is None."""
    data, mime = _image(image_path) if image_path else (None, None)
    kind, tags = _open(path)
    if kind == ".mp3":
        from mutagen.id3 import APIC
        tags.delall("APIC")
        if data:
            tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))
        tags.save(path, v2_version=3)
    elif kind == ".m4a":
        from mutagen.mp4 import MP4Cover
        if data:
            fmt = MP4Cover.FORMAT_PNG if mime == "image/png" else MP4Cover.FORMAT_JPEG
            tags.tags["covr"] = [MP4Cover(data, imageformat=fmt)]
        else:
            tags.tags.pop("covr", None)
        tags.save()
    else:
        from mutagen.flac import Picture
        pic = None
        if data:
            pic = Picture()
            pic.type, pic.mime, pic.desc, pic.data = 3, mime, "Cover", data
            try:
                from PIL import Image
                import io
                with Image.open(io.BytesIO(data)) as im:
                    pic.width, pic.height = im.size
                    pic.depth = 24
            except Exception:
                pass
        if kind == ".flac":
            tags.clear_pictures()
            if pic:
                tags.add_picture(pic)
        else:
            if "metadata_block_picture" in tags.tags:
                del tags.tags["metadata_block_picture"]
            if pic:
                tags.tags["metadata_block_picture"] = [base64.b64encode(pic.write()).decode("ascii")]
        tags.save()
