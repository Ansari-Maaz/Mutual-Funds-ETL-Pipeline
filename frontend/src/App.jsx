import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Activity, ArrowRight, BarChart3, CheckCircle2, ChevronDown, Database, FileJson2, FileText, Globe2, LayoutDashboard, Menu, Moon, PanelLeftClose, PanelLeftOpen, RefreshCw, Sun, Terminal, WalletCards, X, XCircle } from 'lucide-react';
import { request, waitForDatabase } from './api';
import { readOverviewSnapshot, storeOverviewSnapshot } from './overviewSnapshot';
import ApiDocumentation from './ApiDocumentation.jsx';
import FundProfile from './FundProfile.jsx';
import { ApiExplorer, EtlControl, FundExplorer, Overview, Sources, UsCoverage } from './DashboardPages.jsx';

const nav = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'explorer', label: 'API explorer', icon: Terminal },
  { id: 'etl', label: 'ETL control', icon: Activity },
  { id: 'funds', label: 'Fund explorer', icon: WalletCards },
  { id: 'profile', label: 'Fund profile', icon: FileText },
  { id: 'us-coverage', label: 'US coverage', icon: Globe2 },
  { id: 'sources', label: 'Data sources', icon: Database },
];

function fundIdFromPath() {
  const match = window.location.pathname.match(/^\/fund\/(\d+)\/?$/);
  return match ? match[1] : null;
}
function App() {
  const [page, setPage] = useState(() => (fundIdFromPath() ? 'profile' : 'overview'));
  const [profileId, setProfileId] = useState(() => fundIdFromPath() || '');
  const [theme, setTheme] = useState(() => localStorage.getItem('fundflow-theme') || 'light');
  const [snapshot, setSnapshot] = useState(readOverviewSnapshot);
  const [stats, setStats] = useState(null);
  const [sources, setSources] = useState([]);
  const [countries, setCountries] = useState([]);
  const [runs, setRuns] = useState([]);
  const [funds, setFunds] = useState([]);
  const [health, setHealth] = useState('checking');
  const [loadError, setLoadError] = useState('');
  const [toast, setToast] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const loading = useRef(false);
  const load = useCallback(async () => {
    if (loading.current) return;
    loading.current = true;
    setHealth('checking');
    setLoadError('');
    try {
      const h = await waitForDatabase();
      const [s, c, r, f, fundPage] = await Promise.all([
        request('/api/v1/stats'), request('/api/v1/sources'), request('/api/v1/countries'),
        request('/api/v1/etl/runs?limit=8'), request('/api/v1/funds?limit=6&sort=retrieved_at&order=desc'),
      ]);
      const failed = [s, c, r, f, fundPage, h].find((result) => !result.response.ok || !result.body);
      if (failed) throw new Error(failed.body?.error?.message || `API request failed (${failed.response.status})`);
      const liveData = { stats: s.body.data, sources: c.body.data, countries: r.body.data, runs: f.body.data, funds: fundPage.body.data };
      const nextSnapshot = storeOverviewSnapshot(liveData);
      if (!nextSnapshot) throw new Error('The data service returned an incomplete dashboard response.');
      setStats(liveData.stats); setSources(liveData.sources); setCountries(liveData.countries); setRuns(liveData.runs); setFunds(liveData.funds);
      setSnapshot(nextSnapshot);
      setHealth('online');
      setLoadError('');
    } catch (error) { setHealth('offline'); setLoadError(error.message || 'Could not load dashboard data from the API.'); }
    finally { loading.current = false; }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const onPop = () => { const id = fundIdFromPath(); setProfileId(id || ''); setPage(id ? 'profile' : 'overview'); };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('fundflow-theme', theme); }, [theme]);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(''), 3200); return () => clearTimeout(t); }, [toast]);

  if (window.location.pathname.startsWith('/docs')) return <ApiDocumentation />;

  const showingSnapshot = health !== 'online' && Boolean(snapshot);
  const overview = showingSnapshot ? snapshot : { stats, sources, countries, runs, funds };
  const capturedLabel = snapshot ? new Date(snapshot.capturedAt).toLocaleString() : '';

  const navigate = (nextPage) => {
    if (nextPage !== 'profile' && window.location.pathname.startsWith('/fund/')) history.pushState({}, '', '/');
    setPage(nextPage); setSidebarOpen(false);
  };
  const openProfile = (id) => {
    setProfileId(String(id));
    history.pushState({}, '', `/fund/${id}`);
    setPage('profile'); setSidebarOpen(false);
    window.scrollTo({ top: 0 });
  };
  return <div className={`shell ${sidebarOpen ? 'sidebar-open' : ''} ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
    <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setSidebarOpen(false)}/>
    <aside className="sidebar" aria-label="Primary navigation">
      <div className="brand"><div className="brandmark"><BarChart3 size={19}/></div><div><b>FUND<span>FLOW</span></b><small>GLOBAL ETL CONSOLE</small></div><button className="sidebar-close icon-btn" aria-label="Close navigation" onClick={() => setSidebarOpen(false)}><X size={18}/></button></div>
      <div className="workspace-label">WORKSPACE</div>
      <div className="project-chip"><span className="project-icon"><Database size={16}/></span><span><b>Mutual Fund ETL</b><small>PostgreSQL · Python</small></span><ChevronDown size={14}/></div>
      <nav className="side-nav">{nav.map((item) => <button key={item.id} onClick={() => navigate(item.id)} className={page === item.id ? 'active' : ''}><item.icon size={17}/><span>{item.label}</span>{item.id === 'etl' && runs[0]?.status === 'running' && <i className="nav-pulse"/>}</button>)}<a className="side-docs" href="/docs" aria-label="Open API documentation"><FileJson2 size={17}/><span>API documentation</span></a></nav>
      <div className="side-bottom"><div className="side-system"><div className={`status-dot ${health}`}/><div><b>System status</b><small>{health === 'online' ? 'API & database connected' : health === 'checking' ? 'Connecting to data service…' : 'Connection issue'}</small></div><button title="Refresh data" className="icon-btn" onClick={load}><RefreshCw size={14}/></button></div><div className="side-foot"><span>{health === 'online' ? 'DATABASE CONNECTED' : health === 'checking' ? 'CONNECTING TO DATABASE' : showingSnapshot ? 'SAVED DATA AVAILABLE' : 'DATABASE UNAVAILABLE'}</span></div></div>
    </aside>
    <main className="main">
      <header className="topbar"><button className="desktop-sidebar-toggle icon-btn" aria-label={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'} aria-expanded={!sidebarCollapsed} onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>{sidebarCollapsed ? <PanelLeftOpen size={19}/> : <PanelLeftClose size={19}/>}</button><button className="menu-toggle icon-btn" aria-label="Open navigation" aria-expanded={sidebarOpen} onClick={() => setSidebarOpen(true)}><Menu size={19}/></button><a href="/" className="mobile-brand" aria-label="FundFlow home"><span className="mobile-brandmark"><BarChart3 size={16}/></span><b>FUNDFLOW</b></a><div className="crumb"><span>Workspace</span><span className="slash">/</span><b>{nav.find((n) => n.id === page)?.label}</b></div><div className="top-actions"><span className={`live-pill ${health}`}><i/> {health === 'online' ? 'DATABASE ONLINE' : health === 'checking' ? 'CONNECTING TO DATABASE' : showingSnapshot ? 'SAVED DATA' : 'DATABASE OFFLINE'}</span><button className="theme-toggle icon-btn" title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`} onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>{theme === 'light' ? <Moon size={16}/> : <Sun size={16}/>}</button><button className="avatar" title="Administrator">A</button></div></header>
      <div className={`content ${page === 'profile' ? 'content-profile' : ''}`}>{showingSnapshot && page === 'overview' && <div role="status" className="snapshot-notice"><b>Saved overview · {capturedLabel}</b><span>{health === 'checking' ? ' Connecting to the live database. Saved figures are available while the free service wakes up; they will update automatically.' : ' Live data is temporarily unavailable. These are the last verified figures, not real-time data.'}</span></div>}{health === 'checking' && page !== 'overview' && <div role="status" className="loading-box">Connecting to the live database. Detailed records require a live connection.</div>}{loadError && page !== 'profile' && <div className="error-box" role="alert">Live data could not be loaded: {loadError}</div>}{page === 'overview' && <Overview stats={overview.stats} sources={overview.sources} countries={overview.countries} runs={overview.runs} funds={overview.funds} onNavigate={navigate} refresh={load}/>} {page === 'explorer' && <ApiExplorer notify={setToast}/>} {page === 'etl' && <EtlControl countries={countries} sources={sources} runs={runs} notify={setToast} refresh={load}/>} {page === 'funds' && <FundExplorer notify={setToast} onOpenFund={openProfile}/>} {page === 'profile' && <FundProfile fundId={profileId} onBack={() => navigate('funds')} onOpenFund={(id) => { setProfileId(String(id)); history.pushState({}, '', `/fund/${id}`); }}/>} {page === 'sources' && <Sources sources={sources} refresh={load} notify={setToast}/>} {page === 'us-coverage' && <UsCoverage notify={setToast}/>}</div>
      <footer className="footer"><span>FundFlow <b>ETL Console</b></span><span>Source registry & data coverage reflect your configured PostgreSQL database.</span><a href="/docs" aria-label="Open FundFlow API documentation">API documentation <ArrowRight size={11}/></a></footer>
    </main>
    {toast && <div className="toast"><CheckCircle2 size={17}/>{toast}<button onClick={() => setToast('')}><XCircle size={15}/></button></div>}
  </div>;
}

export default App;
