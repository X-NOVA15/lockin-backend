from datetime import timedelta

# Konstanta aturan bisnis LOCKIN
SPAM_WINDOW = timedelta(hours=24)   # Spam dimulai 24 jam sebelum deadline
LOCK_WINDOW = timedelta(hours=6)    # Lock screen aktif di bawah 6 jam

VALID_PRIORITIES = {"LOW", "MEDIUM", "HIGH"}
VALID_SPAM_INTERVALS = {5, 15, 30, 60, 180, 360}

BOOK_SCAN_MINUTES = 60
EMERGENCY_MINUTES = 30
EMERGENCY_PHRASE = (
    "saya berjanji akan menyelesaikan tugas ini setelah urusan ini selesai"
)


def compute_phase(task, now):
    """
    Menentukan fase satu tugas pada waktu tertentu.

    Urutan pengecekan penting: yang paling 'kuat' diperiksa lebih dulu.
      SELESAI     -> tugas sudah ditandai selesai (mematikan semua fase)
      TERLEWAT    -> deadline sudah lewat
      COOLDOWN    -> lock seharusnya aktif, tapi sedang masa tenggang
      LOCK_SCREEN -> sisa waktu < 6 jam, lock aktif, dan tidak dalam tenggang
      SPAM_H1     -> sisa waktu 24 jam s/d 6 jam
      MENDESAK    -> sisa waktu < 6 jam, tapi lock tidak diaktifkan
      NORMAL      -> sisa waktu lebih dari 24 jam
    """
    if task["is_completed"]:
        return "SELESAI"

    remaining = task["deadline_at"] - now

    if remaining <= timedelta(0):
        return "TERLEWAT"

    if remaining < LOCK_WINDOW and task["is_lock_enabled"]:
        until = task["next_unlock_until"]
        if until is not None and now < until:
            return "COOLDOWN"
        return "LOCK_SCREEN"

    if LOCK_WINDOW <= remaining <= SPAM_WINDOW:
        return "SPAM_H1"

    if remaining < LOCK_WINDOW:
        return "MENDESAK"

    return "NORMAL"


def build_task_view(row, now):
    """Mengubah baris database menjadi dictionary siap dikirim sebagai JSON."""
    phase = compute_phase(row, now)
    remaining = row["deadline_at"] - now
    until = row["next_unlock_until"]

    return {
        "id": row["id"],
        "title": row["title"],
        "course_name": row["course_name"],
        "deadline_at": row["deadline_at"].isoformat(),
        "priority": row["priority"],
        "is_completed": bool(row["is_completed"]),
        "is_lock_enabled": bool(row["is_lock_enabled"]),
        "spam_interval_mins": row["spam_interval_mins"],
        "next_unlock_until": until.isoformat() if until else None,
        "morning_reminder": bool(row["morning_reminder"]),
        "notes": row["notes"],
        "phase": phase,
        "spam_active": phase == "SPAM_H1",
        "remaining_seconds": max(0, int(remaining.total_seconds())),
    }