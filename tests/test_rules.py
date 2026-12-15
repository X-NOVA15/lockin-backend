from datetime import datetime, timedelta

import rules

NOW = datetime(2026, 12, 16, 12, 0)


def make_task(hours_left, lock=False, completed=False, unlock_until=None):
    return {
        "deadline_at": NOW + timedelta(hours=hours_left),
        "is_completed": completed,
        "is_lock_enabled": lock,
        "next_unlock_until": unlock_until,
    }


def test_normal_jauh_dari_deadline():
    assert rules.compute_phase(make_task(48), NOW) == "NORMAL"


def test_spam_h1_antara_24_dan_6_jam():
    assert rules.compute_phase(make_task(12), NOW) == "SPAM_H1"


def test_lock_screen_di_bawah_6_jam():
    assert rules.compute_phase(make_task(3, lock=True), NOW) == "LOCK_SCREEN"


def test_mendesak_tanpa_lock():
    assert rules.compute_phase(make_task(3, lock=False), NOW) == "MENDESAK"


def test_cooldown_setelah_buka_kunci():
    task = make_task(3, lock=True, unlock_until=NOW + timedelta(minutes=30))
    assert rules.compute_phase(task, NOW) == "COOLDOWN"


def test_lock_kembali_setelah_tenggang_habis():
    task = make_task(3, lock=True, unlock_until=NOW - timedelta(minutes=1))
    assert rules.compute_phase(task, NOW) == "LOCK_SCREEN"


def test_selesai_mematikan_semua_fase():
    assert rules.compute_phase(make_task(3, lock=True, completed=True), NOW) == "SELESAI"


def test_terlewat():
    assert rules.compute_phase(make_task(-1, lock=True), NOW) == "TERLEWAT"