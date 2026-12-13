from __future__ import annotations

import time
from typing import Optional

import streamlit as st


def is_rate_limited(key: str, cooldown_seconds: int = 2) -> bool:
    bucket_key = "_rate_limiter"
    if bucket_key not in st.session_state:
        st.session_state[bucket_key] = {}

    last_seen = st.session_state[bucket_key].get(key)
    now = time.time()
    if last_seen is not None and now - last_seen < cooldown_seconds:
        return True

    st.session_state[bucket_key][key] = now
    return False
