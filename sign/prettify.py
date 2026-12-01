import streamlit as st

GLOBAL_CSS = """
<style>
/***** Layout tweaks *****/
.block-container { padding-top: 2rem; padding-bottom: 2rem; }

/***** Hide Streamlit chrome/branding *****/
#MainMenu { display: none !important; } 
footer { visibility: hidden !important; height: 0 !important; }
[data-testid="stStatusWidget"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],--
[data-testid="stDeployButton"],
# header [data-testid="baseButton-header"] { display: none !important; }

:root {
  --green: #22c55e;
  --card-bg: #121812;
  --card-border: rgba(255,255,255,0.08);
  --text: #e5e7eb;
}

/***** Cards *****/
.card {
  background: var(--card-bg);
  border-radius: 12px;
  padding: 1rem 1rem;
  border: 1px solid var(--card-border);
  color: var(--text);
}
.card h4 { margin: 0 0 .5rem 0; color: var(--text); }
.card p { margin: 0; color: var(--text); }

/***** Confidence *****/
.conf-wrapper { margin-top: .5rem; color: var(--text); }
.conf-bar {
  width: 100%;
  height: 14px;
  background: #1f2920;
  border-radius: 999px;
  overflow: hidden;
  border: 1px solid var(--card-border);
}
.conf-fill { height: 100%; background: linear-gradient(90deg, #7f1d1d, var(--green)); }
.conf-score { font-weight: 600; color: var(--text); }

/***** Badges *****/
.badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px; font-weight: 600;
}
.badge-ok { background: rgba(34,197,94,0.15); color: #86efac; border: 1px solid rgba(34,197,94,0.35); }
.badge-bad { background: rgba(239,68,68,0.15); color: #fca5a5; border: 1px solid rgba(239,68,68,0.35); }

/***** Hero *****/
.hero {
  padding: 2.5rem 2rem; border-radius: 16px;
  background: linear-gradient(135deg, rgba(34,197,94,0.10), rgba(34,197,94,0.02));
  border: 1px solid var(--card-border);
  color: var(--text);
}
.hero h1 { font-size: 2rem; margin: 0 0 .5rem 0; color: var(--text); }
.hero p { opacity: .9; margin: 0 0 1rem 0; }
.hero .cta { display: inline-block; margin-right: .5rem; padding: .6rem 1rem; border-radius: 10px; font-weight: 600; }
.hero .primary { background: var(--green); color: #0b0f0c; }
.hero .secondary { background: #0b0f0c; color: var(--text); border: 1px solid var(--card-border); }
</style>
"""


def inject_css():
  st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def confidence_bar(score: float, threshold: float):
  pct = max(0.0, min(100.0, score * 100.0))
  st.markdown(
      f"""
<div class="conf-wrapper">
  <div class="conf-score">Confidence: {pct:.1f}% (threshold {threshold*100:.0f}%)</div>
  <div class="conf-bar"><div class="conf-fill" style="width: {pct:.1f}%;"></div></div>
</div>
""",
      unsafe_allow_html=True,
  )


def hero(title: str, subtitle: str):
  st.markdown(
      f"""
<div class="hero">
  <h1>{title}</h1>
  <p>{subtitle}</p>
  <span class="cta primary">Get Started</span>
  <span class="cta secondary">Learn More</span>
</div>
""",
      unsafe_allow_html=True,
  )
