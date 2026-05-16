// TikTok Trend Tracker - Pro Max UI

const API_BASE = window.location.pathname.replace(/\/$/, '');
let currentRegion = 'TH';
let currentTab = 'hashtags';
let historyChart = null;
let allData = { hashtags: [], music: [], creators: [] };

// --- Utility ---

function formatNumber(n) {
    if (!n) return '0';
    if (n >= 1_000_000_000) return (n / 1_000_000_000).toFixed(1) + 'B';
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000) return (n / 1_000).toFixed(1) + 'K';
    return n.toLocaleString();
}

function rankClass(rank) {
    if (rank === 1) return 'rank-1';
    if (rank === 2) return 'rank-2';
    if (rank === 3) return 'rank-3';
    return 'rank-default';
}

function changeHTML(diff, type) {
    if (type === 'new' || type === '1') return '<span class="change-new">NEW</span>';
    if (!diff || diff === 0) return '<span class="change-same">&mdash;</span>';
    if (diff > 0) return `<span class="change-up">&uarr; ${diff}</span>`;
    return `<span class="change-down">&darr; ${Math.abs(diff)}</span>`;
}

function drawSparkline(canvas, values, color) {
    if (!values || values.length === 0) return;

    // Extract numeric values if items are objects with {time, value}
    const nums = values.map(v => (typeof v === 'object' ? v.value : v));

    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.width / dpr;
    const h = canvas.height / dpr;

    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    ctx.scale(dpr, dpr);

    const max = Math.max(...nums);
    const min = Math.min(...nums);
    const range = max - min || 1;
    const c = color || '#25f4ee';

    ctx.clearRect(0, 0, w, h);

    // Line
    ctx.strokeStyle = c;
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.beginPath();

    const pad = 3;
    nums.forEach((v, i) => {
        const x = pad + (i / (nums.length - 1)) * (w - pad * 2);
        const y = pad + (1 - (v - min) / range) * (h - pad * 2);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.stroke();

    // Gradient fill
    const lastX = pad + (w - pad * 2);
    ctx.lineTo(lastX, h);
    ctx.lineTo(pad, h);
    ctx.closePath();
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    // Convert hex to rgba for gradient
    const hexToRgba = (hex, a) => {
        const r = parseInt(hex.slice(1,3), 16);
        const g = parseInt(hex.slice(3,5), 16);
        const b = parseInt(hex.slice(5,7), 16);
        return `rgba(${r},${g},${b},${a})`;
    };
    grad.addColorStop(0, hexToRgba(c, 0.15));
    grad.addColorStop(1, hexToRgba(c, 0));
    ctx.fillStyle = grad;
    ctx.fill();

    // End dot
    const lastVal = nums[nums.length - 1];
    const dotX = lastX;
    const dotY = pad + (1 - (lastVal - min) / range) * (h - pad * 2);
    ctx.beginPath();
    ctx.arc(dotX, dotY, 2.5, 0, Math.PI * 2);
    ctx.fillStyle = c;
    ctx.fill();
}

// --- API ---

async function fetchAPI(endpoint) {
    try {
        const res = await fetch(`${API_BASE}/api/${endpoint}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return await res.json();
    } catch (e) {
        console.error('API Error:', e);
        return null;
    }
}

// --- Render ---

function renderHashtags(data) {
    const tbody = document.getElementById('hashtagsBody');
    if (!data || data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="no-data"><div class="no-data-icon">#</div>No data yet</td></tr>';
        return;
    }

    tbody.innerHTML = data.map((item, idx) => {
        const canvasId = `spark-h-${idx}`;
        const name = item.hashtag_name || '';
        return `<tr style="animation-delay:${idx * 30}ms">
            <td class="col-rank"><span class="rank ${rankClass(item.rank)}">${item.rank}</span></td>
            <td><span class="hashtag-name" onclick="showHistory('${name.replace(/'/g, "\\'")}')">${name}</span></td>
            <td class="col-num hide-mobile"><span class="num">${formatNumber(item.publish_count)}</span></td>
            <td class="col-num"><span class="num">${formatNumber(item.video_views)}</span></td>
            <td class="col-trend hide-mobile"><canvas id="${canvasId}" class="sparkline" width="120" height="36"></canvas></td>
            <td class="col-change">${changeHTML(item.rank_diff, item.rank_diff_type)}</td>
        </tr>`;
    }).join('');

    requestAnimationFrame(() => {
        data.forEach((item, idx) => {
            const canvas = document.getElementById(`spark-h-${idx}`);
            if (canvas && item.trend_values && item.trend_values.length > 0) {
                drawSparkline(canvas, item.trend_values, '#25f4ee');
            }
        });
    });
}

function renderMusic(data) {
    const tbody = document.getElementById('musicBody');
    if (!data || data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="no-data"><div class="no-data-icon">&#9835;</div>No data yet</td></tr>';
        return;
    }

    tbody.innerHTML = data.map((item, idx) => {
        const canvasId = `spark-m-${idx}`;
        return `<tr style="animation-delay:${idx * 30}ms">
            <td class="col-rank"><span class="rank ${rankClass(item.rank)}">${item.rank}</span></td>
            <td><span class="song-name">${item.song_name || ''}</span></td>
            <td class="hide-mobile"><span class="artist-name">${item.artist || '—'}</span></td>
            <td class="col-trend hide-mobile"><canvas id="${canvasId}" class="sparkline" width="120" height="36"></canvas></td>
            <td class="col-change">${changeHTML(item.rank_diff, '')}</td>
        </tr>`;
    }).join('');

    requestAnimationFrame(() => {
        data.forEach((item, idx) => {
            const canvas = document.getElementById(`spark-m-${idx}`);
            if (canvas && item.trend_values && item.trend_values.length > 0) {
                drawSparkline(canvas, item.trend_values, '#fe2c55');
            }
        });
    });
}

function renderCreators(data) {
    const tbody = document.getElementById('creatorsBody');
    if (!data || data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" class="no-data"><div class="no-data-icon">&#9734;</div>No data yet</td></tr>';
        return;
    }

    tbody.innerHTML = data.map((item, idx) => `<tr style="animation-delay:${idx * 30}ms">
        <td class="col-rank"><span class="rank ${rankClass(item.rank)}">${item.rank}</span></td>
        <td><span class="creator-name">${item.nickname || ''}</span></td>
        <td class="col-num"><span class="num">${formatNumber(item.follower_count)}</span></td>
        <td class="col-num hide-mobile"><span class="num">${formatNumber(item.liked_count)}</span></td>
    </tr>`).join('');
}

// --- Stats Cards ---

function updateStats(hashtagCount, musicCount, creatorCount, lastScrape) {
    document.getElementById('statHashtags').textContent = hashtagCount;
    document.getElementById('statMusic').textContent = musicCount;
    document.getElementById('statCreators').textContent = creatorCount;

    const tabH = document.getElementById('tabCountHashtags');
    const tabM = document.getElementById('tabCountMusic');
    const tabC = document.getElementById('tabCountCreators');
    if (tabH) tabH.textContent = hashtagCount;
    if (tabM) tabM.textContent = musicCount;
    if (tabC) tabC.textContent = creatorCount;

    if (lastScrape) {
        const d = new Date(lastScrape + 'Z');
        const timeStr = d.toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' });
        const dateStr = d.toLocaleDateString('th-TH', { day: 'numeric', month: 'short' });
        document.getElementById('statTime').textContent = timeStr;
        document.getElementById('lastUpdated').textContent = `Updated ${dateStr} ${timeStr}`;
    } else {
        document.getElementById('statTime').textContent = '—';
        document.getElementById('lastUpdated').textContent = 'Waiting for first scrape...';
    }
}

// --- Search ---

function setupSearch() {
    const input = document.getElementById('searchInput');
    let debounceTimer;

    input.addEventListener('input', () => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
            const q = input.value.toLowerCase().trim();
            filterTable(q);
        }, 200);
    });
}

function filterTable(query) {
    if (!query) {
        // Show all rows
        renderCurrentTab();
        return;
    }

    if (currentTab === 'hashtags') {
        const filtered = allData.hashtags.filter(i =>
            (i.hashtag_name || '').toLowerCase().includes(query)
        );
        renderHashtags(filtered);
    } else if (currentTab === 'music') {
        const filtered = allData.music.filter(i =>
            (i.song_name || '').toLowerCase().includes(query) ||
            (i.artist || '').toLowerCase().includes(query)
        );
        renderMusic(filtered);
    } else if (currentTab === 'creators') {
        const filtered = allData.creators.filter(i =>
            (i.nickname || '').toLowerCase().includes(query)
        );
        renderCreators(filtered);
    }
}

function renderCurrentTab() {
    renderHashtags(allData.hashtags);
    renderMusic(allData.music);
    renderCreators(allData.creators);
}

// --- History Modal ---

async function showHistory(hashtagName) {
    const modal = document.getElementById('historyModal');
    const title = document.getElementById('modalTitle');
    title.textContent = `#${hashtagName}`;
    modal.classList.add('active');

    const result = await fetchAPI(`history/hashtag/${encodeURIComponent(hashtagName)}?days=30`);
    if (!result || !result.data || result.data.length === 0) {
        title.textContent = `#${hashtagName} — no history yet`;
        return;
    }

    const labels = result.data.map(d => {
        const date = new Date(d.scraped_at);
        return `${date.getDate()}/${date.getMonth() + 1}`;
    });
    const ranks = result.data.map(d => d.rank);
    const views = result.data.map(d => d.video_views);

    const ctx = document.getElementById('historyChart').getContext('2d');
    if (historyChart) historyChart.destroy();

    historyChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [
                {
                    label: 'Rank',
                    data: ranks,
                    borderColor: '#25f4ee',
                    backgroundColor: 'rgba(37, 244, 238, 0.08)',
                    fill: true,
                    yAxisID: 'y',
                    tension: 0.4,
                    borderWidth: 2,
                    pointRadius: 3,
                    pointBackgroundColor: '#25f4ee',
                },
                {
                    label: 'Views',
                    data: views,
                    borderColor: '#fe2c55',
                    backgroundColor: 'rgba(254, 44, 85, 0.08)',
                    fill: true,
                    yAxisID: 'y1',
                    tension: 0.4,
                    borderWidth: 2,
                    pointRadius: 3,
                    pointBackgroundColor: '#fe2c55',
                },
            ],
        },
        options: {
            responsive: true,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: {
                    labels: { color: '#8888a0', font: { family: 'Inter', size: 12 }, usePointStyle: true, pointStyle: 'circle' },
                },
                tooltip: {
                    backgroundColor: '#1c1c28',
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderWidth: 1,
                    titleColor: '#e4e4ec',
                    bodyColor: '#8888a0',
                    cornerRadius: 10,
                    padding: 12,
                },
            },
            scales: {
                x: {
                    ticks: { color: '#55556a', font: { size: 11 } },
                    grid: { color: 'rgba(255,255,255,0.04)' },
                },
                y: {
                    type: 'linear',
                    position: 'left',
                    reverse: true,
                    title: { display: true, text: 'Rank', color: '#25f4ee', font: { size: 11, weight: 600 } },
                    ticks: { color: '#25f4ee', font: { size: 11 } },
                    grid: { color: 'rgba(255,255,255,0.04)' },
                },
                y1: {
                    type: 'linear',
                    position: 'right',
                    title: { display: true, text: 'Views', color: '#fe2c55', font: { size: 11, weight: 600 } },
                    ticks: { color: '#fe2c55', font: { size: 11 }, callback: v => formatNumber(v) },
                    grid: { drawOnChartArea: false },
                },
            },
        },
    });
}

// --- Data Loading ---

async function loadData() {
    const region = currentRegion;

    const [hashtags, music, creators, stats] = await Promise.all([
        fetchAPI(`trending/hashtags?region=${region}`),
        fetchAPI(`trending/music?region=${region}`),
        fetchAPI(`trending/creators?region=${region}`),
        fetchAPI('stats'),
    ]);

    allData.hashtags = hashtags?.data || [];
    allData.music = music?.data || [];
    allData.creators = creators?.data || [];

    renderCurrentTab();

    updateStats(
        allData.hashtags.length,
        allData.music.length,
        allData.creators.length,
        stats?.last_scrape
    );

    // Clear search on region change
    const searchInput = document.getElementById('searchInput');
    if (searchInput) searchInput.value = '';
}

// --- Event Listeners ---

document.querySelectorAll('.region-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.region-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        currentRegion = btn.dataset.region;
        loadData();
    });
});

document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
        currentTab = tab.dataset.tab;

        // Re-filter if search is active
        const q = document.getElementById('searchInput')?.value?.trim();
        if (q) filterTable(q.toLowerCase());
    });
});

document.getElementById('modalClose').addEventListener('click', () => {
    document.getElementById('historyModal').classList.remove('active');
    if (historyChart) historyChart.destroy();
});

document.getElementById('historyModal').addEventListener('click', (e) => {
    if (e.target === e.currentTarget) {
        e.currentTarget.classList.remove('active');
        if (historyChart) historyChart.destroy();
    }
});

// Keyboard shortcut: Escape to close modal
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        document.getElementById('historyModal').classList.remove('active');
        if (historyChart) historyChart.destroy();
    }
});

// --- Init ---
setupSearch();
loadData();
