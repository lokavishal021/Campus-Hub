import { useCallback, useEffect, useState } from 'react';
import { AnimatePresence } from 'framer-motion';
import { api } from './services/api';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import UploadResourceModal from './components/UploadResourceModal';
import EditResourceModal from './components/EditResourceModal';
import DeleteResourceModal from './components/DeleteResourceModal';
import ResourceViewerModal from './components/ResourceViewerModal';
import BackendSettingsModal from './components/BackendSettingsModal';
import CacheToast from './components/CacheToast';
import { PageTransition } from './components/MotionPrimitives';
import OverviewPage from './pages/OverviewPage';
import ResourceLibraryPage from './pages/ResourceLibraryPage';
import TimetablePage from './pages/TimetablePage';
import AnnouncementsPage from './pages/AnnouncementsPage';
import CacheIntelligencePage from './pages/CacheIntelligencePage';
import PolicyComparisonPage from './pages/PolicyComparisonPage';
import BenchmarkResultsPage from './pages/BenchmarkResultsPage';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [librarySubject, setLibrarySubject] = useState('All');

  const [resources, setResources] = useState([]);
  const [timetable, setTimetable] = useState([]);
  const [announcements, setAnnouncements] = useState([]);
  const [cacheStats, setCacheStats] = useState(null);
  const [policyResults, setPolicyResults] = useState(null);
  const [recordedSequence, setRecordedSequence] = useState([]);
  const [memoryDemoState, setMemoryDemoState] = useState(null);
  const [backendMode, setBackendMode] = useState(api.getConfig().mode);
  const [apiError, setApiError] = useState('');

  const [uploadOpen, setUploadOpen] = useState(false);
  const [editingResource, setEditingResource] = useState(null);
  const [deletingResource, setDeletingResource] = useState(null);
  const [backendModalOpen, setBackendModalOpen] = useState(false);
  const [viewerState, setViewerState] = useState({ resource: null, cacheEvent: null });
  const [toastEvent, setToastEvent] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const loadAllData = useCallback(async () => {
    setApiError('');
    setBackendMode(api.getConfig().mode);
    try {
      const [resData, ttData, annData, statsData, allStatsData, memoryData] = await Promise.all([
        api.getResources(),
        api.getTimetable(),
        api.getAnnouncements(),
        api.getCacheStats(),
        api.getAllCacheStats(),
        api.getMemoryPressureState(),
      ]);
      setResources(resData.resources || []);
      setTimetable(ttData.classes || []);
      setAnnouncements(annData.announcements || []);
      setCacheStats(statsData);
      setPolicyResults(allStatsData);
      setMemoryDemoState(memoryData);
      if (allStatsData?.comparedSequence?.length) {
        setRecordedSequence(allStatsData.comparedSequence);
      }
    } catch (err) {
      setApiError(
        `Unable to reach FastAPI backend (${err.message}). Open Backend Settings to verify URL or switch to Preview Mode.`
      );
    }
  }, []);

  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  // Auto-hide floating cache toast after 4.5s
  useEffect(() => {
    if (!toastEvent) return;
    const t = setTimeout(() => setToastEvent(null), 4500);
    return () => clearTimeout(t);
  }, [toastEvent]);

  // Auto-hide resource action feedback after 4.5s
  useEffect(() => {
    if (!feedback) return;
    const t = setTimeout(() => setFeedback(null), 4500);
    return () => clearTimeout(t);
  }, [feedback]);

  const handleGlobalSearch = (val) => {
    setSearchQuery(val);
    if (val.trim() && activeTab !== 'resources') {
      setActiveTab('resources');
    }
  };

  const handleAccessResource = async (resObj, openModal = true) => {
    try {
      const result = await api.accessResource(resObj.id || resObj.cacheKey);
      const [updatedStats, allStatsData, updatedResList] = await Promise.all([
        api.getCacheStats(),
        api.getAllCacheStats(),
        api.getResources(),
      ]);
      const accessedKey = result.cacheEvent?.key || resObj.cacheKey || resObj.id;
      setCacheStats(updatedStats);
      setPolicyResults(allStatsData);
      setResources(updatedResList.resources || []);
      if (accessedKey) {
        setRecordedSequence((prev) => [...prev, accessedKey]);
      }
      setToastEvent(result.cacheEvent);

      if (openModal) {
        setViewerState({
          resource: result.resource || resObj,
          cacheEvent: result.cacheEvent,
        });
      }
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleChangePolicy = async (policy, capacity) => {
    try {
      const nextStats = await api.setCachePolicy(policy, capacity);
      const allStatsData = await api.getAllCacheStats();
      setCacheStats(nextStats);
      setPolicyResults(allStatsData);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleResetCache = async (capacity) => {
    try {
      const nextStats = await api.resetCache(capacity);
      const allStatsData = await api.getAllCacheStats();
      setCacheStats(nextStats);
      setPolicyResults(allStatsData);
      setToastEvent(null);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleResetAllCaches = async (capacity) => {
    try {
      const allStatsData = await api.resetAllCaches(capacity);
      setPolicyResults(allStatsData);
      setCacheStats(allStatsData.policies?.[allStatsData.activePolicy] || null);
      setRecordedSequence([]);
      setToastEvent(null);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleCompareAllPolicies = async (sequence, capacity) => {
    try {
      const allStatsData = await api.compareAllPolicies(sequence, capacity);
      setPolicyResults(allStatsData);
      setCacheStats(allStatsData.policies?.[allStatsData.activePolicy] || null);
      if (allStatsData?.comparedSequence?.length) {
        setRecordedSequence(allStatsData.comparedSequence);
      }
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleInjectMemoryWorkload = async (config) => {
    try {
      const nextMemoryState = await api.injectMemoryWorkload(config);
      setMemoryDemoState(nextMemoryState);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleOptimizeMemoryWorkload = async (config) => {
    try {
      const nextMemoryState = await api.optimizeMemoryWorkload(config);
      setMemoryDemoState(nextMemoryState);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const handleResetMemoryDemo = async () => {
    try {
      const nextMemoryState = await api.resetMemoryDemo();
      setMemoryDemoState(nextMemoryState);
    } catch (err) {
      setApiError(err.message);
    }
  };

  const refreshResourcesAndStats = async () => {
    const [updatedResList, updatedStats, allStatsData] = await Promise.all([
      api.getResources(),
      api.getCacheStats(),
      api.getAllCacheStats(),
    ]);
    setResources(updatedResList.resources || []);
    setCacheStats(updatedStats);
    setPolicyResults(allStatsData);
  };

  const handleUploaded = async (createdResource) => {
    await refreshResourcesAndStats();
    setActiveTab('resources');
    setFeedback({
      type: 'success',
      message: `Uploaded "${createdResource?.title || 'resource'}" successfully.`,
    });
  };

  const handleUpdated = async (updatedResource) => {
    await refreshResourcesAndStats();
    setViewerState((prev) =>
      prev.resource &&
      updatedResource &&
      (prev.resource.id === updatedResource.id ||
        prev.resource.cacheKey === updatedResource.cacheKey)
        ? { ...prev, resource: updatedResource }
        : prev
    );
    setFeedback({
      type: 'success',
      message: `Updated "${updatedResource?.title || 'resource'}" successfully.`,
    });
  };

  const handleDeleted = async (deletedResource) => {
    await refreshResourcesAndStats();
    setViewerState((prev) =>
      prev.resource &&
      deletedResource &&
      (prev.resource.id === deletedResource.id ||
        prev.resource.cacheKey === deletedResource.cacheKey)
        ? { resource: null, cacheEvent: null }
        : prev
    );
    setFeedback({
      type: 'success',
      message: `Deleted "${deletedResource?.title || 'resource'}" successfully.`,
    });
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
        cacheStats={cacheStats}
        backendMode={backendMode}
        onOpenBackendModal={() => setBackendModalOpen(true)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          onOpenMobileNav={() => setMobileNavOpen(true)}
          searchQuery={searchQuery}
          onSearchChange={handleGlobalSearch}
          onOpenUpload={() => setUploadOpen(true)}
          cacheStats={cacheStats}
          onNavigateTab={setActiveTab}
          backendMode={backendMode}
          onOpenBackendModal={() => setBackendModalOpen(true)}
        />

        {/* Error banner when Live mode cannot reach FastAPI */}
        {apiError && (
          <div className="mx-4 sm:mx-6 lg:mx-8 mt-4 p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between gap-3">
            <span>{apiError}</span>
            <button
              onClick={() => setBackendModalOpen(true)}
              className="px-3 py-1.5 rounded-lg bg-rose-600 text-white font-semibold shrink-0 cursor-pointer"
            >
              Configure Backend
            </button>
          </div>
        )}

        {/* Success / Action Feedback Banner */}
        {feedback && (
          <div
            className={`mx-4 sm:mx-6 lg:mx-8 mt-4 p-3.5 rounded-xl border text-xs flex items-center justify-between gap-3 ${
              feedback.type === 'error'
                ? 'bg-rose-50 border-rose-200 text-rose-800'
                : 'bg-emerald-50 border-emerald-200 text-emerald-800'
            }`}
          >
            <span className="font-medium">{feedback.message}</span>
            <button
              type="button"
              onClick={() => setFeedback(null)}
              className="px-2.5 py-1 rounded-lg bg-white/80 hover:bg-white text-slate-700 font-semibold shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1440px] w-full mx-auto">
          <AnimatePresence mode="wait">
            <PageTransition key={activeTab}>
              {activeTab === 'overview' && (
                <OverviewPage
                  resources={resources}
                  cacheStats={cacheStats}
                  timetable={timetable}
                  announcements={announcements}
                  onOpenResource={(r) => handleAccessResource(r, true)}
                  onNavigate={setActiveTab}
                  onSelectSubject={(subj) => {
                    setLibrarySubject(subj);
                    setActiveTab('resources');
                  }}
                />
              )}

              {activeTab === 'resources' && (
                <ResourceLibraryPage
                  resources={resources}
                  cacheStats={cacheStats}
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  initialSubject={librarySubject}
                  onOpenResource={(r) => handleAccessResource(r, true)}
                  onOpenUpload={() => setUploadOpen(true)}
                  onEditResource={(r) => setEditingResource(r)}
                  onDeleteResource={(r) => setDeletingResource(r)}
                />
              )}

              {activeTab === 'timetable' && <TimetablePage classes={timetable} />}

              {activeTab === 'announcements' && (
                <AnnouncementsPage announcements={announcements} />
              )}

              {activeTab === 'cache-intelligence' && (
                <CacheIntelligencePage
                  resources={resources}
                  cacheStats={cacheStats}
                  policyResults={policyResults}
                  recordedSequence={recordedSequence}
                  memoryDemoState={memoryDemoState}
                  onChangePolicy={handleChangePolicy}
                  onResetCache={handleResetCache}
                  onCompareAll={handleCompareAllPolicies}
                  onResetAll={handleResetAllCaches}
                  onInjectMemoryWorkload={handleInjectMemoryWorkload}
                  onOptimizeMemoryWorkload={handleOptimizeMemoryWorkload}
                  onResetMemoryDemo={handleResetMemoryDemo}
                  onTriggerAccess={(r) => handleAccessResource(r, false)}
                  backendMode={backendMode}
                />
              )}

              {activeTab === 'comparison' && <PolicyComparisonPage />}

              {activeTab === 'benchmarks' && (
                <BenchmarkResultsPage backendMode={backendMode} />
              )}
            </PageTransition>
          </AnimatePresence>
        </main>
      </div>

      {/* Modals & Floating Telemetry */}
      <UploadResourceModal
        isOpen={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={handleUploaded}
      />

      <EditResourceModal
        resource={editingResource}
        isOpen={Boolean(editingResource)}
        onClose={() => setEditingResource(null)}
        onUpdated={handleUpdated}
      />

      <DeleteResourceModal
        resource={deletingResource}
        isOpen={Boolean(deletingResource)}
        onClose={() => setDeletingResource(null)}
        onDeleted={handleDeleted}
      />

      <ResourceViewerModal
        resource={viewerState.resource}
        cacheEvent={viewerState.cacheEvent}
        onClose={() => setViewerState({ resource: null, cacheEvent: null })}
      />

      <BackendSettingsModal
        isOpen={backendModalOpen}
        onClose={() => setBackendModalOpen(false)}
        onConfigUpdated={loadAllData}
      />

      <CacheToast
        event={toastEvent}
        onInspect={() => {
          setToastEvent(null);
          setActiveTab('cache-intelligence');
        }}
      />
    </div>
  );
}
