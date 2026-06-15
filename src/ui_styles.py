APP_CSS = """
<style>
/* Modern typography and general styles */
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: #0b0f19;
    color: #f1f5f9;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: #0f172a !important;
    border-right: 1px solid #1e293b !important;
}

/* Custom cards and headers */
.hero {
    background: linear-gradient(135deg, #1e1b4b 0%, #311042 50%, #0b0f19 100%);
    border: 1px solid #312e81;
    border-radius: 24px;
    padding: 32px 36px;
    margin-bottom: 24px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.4);
    position: relative;
    overflow: hidden;
}

.hero::after {
    content: '';
    position: absolute;
    top: -50%;
    left: -50%;
    width: 200%;
    height: 200%;
    background: radial-gradient(circle, rgba(99,102,241,0.15) 0%, transparent 60%);
    pointer-events: none;
}

.hero-title {
    font-size: 42px;
    font-weight: 800;
    color: #ffffff;
    letter-spacing: -0.05em;
    background: linear-gradient(to right, #ffffff, #c084fc, #6366f1);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.hero-subtitle {
    max-width: 1000px;
    margin-top: 12px;
    font-size: 16px;
    color: #94a3b8;
    line-height: 1.6;
}

.metric-card {
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid #1e293b;
    border-radius: 20px;
    padding: 20px;
    box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    backdrop-filter: blur(10px);
}

.metric-card:hover {
    transform: translateY(-4px);
    border-color: #6366f1;
    box-shadow: 0 8px 30px rgba(99, 102, 241, 0.2);
}

.metric-label {
    color: #94a3b8;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.metric-value {
    color: #ffffff;
    font-size: 32px;
    font-weight: 800;
    margin-top: 6px;
}

.metric-note {
    color: #64748b;
    font-size: 12px;
    margin-top: 4px;
}

.panel {
    background: rgba(30, 41, 59, 0.4);
    border: 1px solid #334155;
    border-radius: 20px;
    padding: 20px;
    margin: 10px 0 16px 0;
    backdrop-filter: blur(8px);
}

.status-pill {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    margin-right: 8px;
    margin-top: 6px;
    border: 1px solid #334155;
    color: #cbd5e1;
    background: #1e293b;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

.pill-ok {
    background: rgba(6, 78, 59, 0.3) !important;
    color: #34d399 !important;
    border-color: #059669 !important;
}

.pill-warn {
    background: rgba(120, 53, 4, 0.3) !important;
    color: #fbbf24 !important;
    border-color: #d97706 !important;
}

.pill-danger {
    background: rgba(127, 29, 29, 0.3) !important;
    color: #f87171 !important;
    border-color: #dc2626 !important;
}

.pill-blue {
    background: rgba(30, 58, 138, 0.3) !important;
    color: #60a5fa !important;
    border-color: #2563eb !important;
}

.memory-box {
    background: rgba(15, 23, 42, 0.4);
    border: 1px solid #1e293b;
    border-left: 6px solid #6366f1;
    border-radius: 16px;
    padding: 16px 20px;
    margin: 12px 0;
    transition: all 0.2s ease;
}

.memory-box:hover {
    border-color: #4f46e5;
    border-left-color: #818cf8;
    background: rgba(15, 23, 42, 0.6);
}

/* Custom server state status indicators */
.server-badge {
    display: flex;
    align-items: center;
    gap: 12px;
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid #1e293b;
    padding: 14px 20px;
    border-radius: 16px;
    font-weight: 600;
    font-size: 14px;
    margin-bottom: 20px;
}

.status-dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    display: inline-block;
}

.dot-online {
    background: #10b981;
    box-shadow: 0 0 10px #10b981;
}

.dot-offline {
    background: #ef4444;
    box-shadow: 0 0 10px #ef4444;
}

/* Align plotly charts styling */
div[data-testid="stPlotlyChart"] {
    background: rgba(15, 23, 42, 0.4) !important;
    border: 1px solid #1e293b !important;
    border-radius: 20px !important;
    padding: 10px !important;
}
</style>
"""
