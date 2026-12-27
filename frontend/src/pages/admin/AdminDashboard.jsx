import React, { useEffect, useState } from "react";
import { BookOpen, ClipboardCheck, Download, GraduationCap, Lightbulb, Sparkles, TrendingUp, Users } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { CourseComparisonBar, PassFailPie, TopicAccuracyBar } from "../../components/charts/Charts";
import { Alert, PageHeader, Spinner, StatCard } from "../../components/common/UI";

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/admin/analytics/overview/")
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleExport = async () => {
    try {
      const resp = await api.get("/admin/reports/export/", { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([resp.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "platform_performance_report.csv");
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to export report."));
    }
  };

  if (loading) return <Spinner label="Loading platform analytics..." />;
  if (error) return <Alert type="error" message={error} />;

  const k = data.kpis;

  return (
    <div>
      <PageHeader
        title="Platform Overview"
        subtitle="Real-time metrics computed directly from PostgreSQL records."
        actions={
          <button onClick={handleExport} className="btn-secondary">
            <Download className="w-4 h-4" />
            Export CSV Report
          </button>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <StatCard label="Active Students" value={k.total_students} icon={Users} tone="emerald" />
        <StatCard label="Instructors" value={k.total_instructors} icon={GraduationCap} tone="sky" />
        <StatCard label="Active Courses" value={k.total_courses} icon={BookOpen} tone="indigo" />
        <StatCard label="Published Assessments" value={k.published_assessments} icon={ClipboardCheck} tone="indigo" />
        <StatCard label="Completed Attempts" value={k.total_attempts} icon={TrendingUp} tone="sky" />
        <StatCard label="Platform Avg Score" value={`${k.average_score}%`} icon={TrendingUp} tone={k.average_score >= 50 ? "emerald" : "rose"} />
        <StatCard label="Pending AI Draft Qs" value={k.pending_ai_reviews} hint="Awaiting instructor approval" icon={Sparkles} tone="amber" />
        <StatCard label="Open Recommendations" value={k.open_recommendations} hint="Topics below 50%" icon={Lightbulb} tone="rose" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        <div className="card p-5 lg:col-span-2">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Course Enrollment & Average Score</h2>
          <CourseComparisonBar data={data.course_breakdown} />
        </div>
        <div className="card p-5">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Pass / Fail Distribution</h2>
          <PassFailPie data={data.pass_fail} />
        </div>
      </div>

      <div className="card p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-base font-semibold text-slate-900">Topic Accuracy Across Platform</h2>
          <span className="text-xs text-slate-500">Bars in red fall below the 50% mastery threshold</span>
        </div>
        <TopicAccuracyBar data={data.topic_accuracy} />
      </div>
    </div>
  );
}
