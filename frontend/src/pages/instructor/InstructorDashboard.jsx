import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, BookOpen, ClipboardCheck, Download, Sparkles, TrendingUp, Users } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { PassFailPie, TopicAccuracyBar } from "../../components/charts/Charts";
import { Alert, Badge, PageHeader, Spinner, StatCard } from "../../components/common/UI";

export default function InstructorDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/instructor/analytics/overview/")
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const exportCsv = async () => {
    try {
      const resp = await api.get("/instructor/reports/export/", { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([resp.data]));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", "course_performance_report.csv");
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  if (loading) return <Spinner label="Loading instructor dashboard..." />;
  if (error) return <Alert type="error" message={error} />;

  const k = data.kpis;

  return (
    <div>
      <PageHeader
        title="Instructor Dashboard"
        subtitle="Review AI-generated assessments, monitor student progress, and catch weak topics early."
        actions={
          <>
            <button onClick={exportCsv} className="btn-secondary">
              <Download className="w-4 h-4" /> Export CSV
            </button>
            <Link to="/instructor/assessments" className="btn-primary">
              <Sparkles className="w-4 h-4" /> Assessments & AI
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <StatCard label="Assigned Courses" value={k.total_courses} icon={BookOpen} tone="indigo" />
        <StatCard label="Enrolled Students" value={k.enrolled_students} icon={Users} tone="sky" />
        <StatCard label="Pending AI Draft Qs" value={k.pending_draft_questions} hint={`${k.pending_requests} student request(s)`} icon={Sparkles} tone="amber" />
        <StatCard label="Average Score" value={`${k.average_score}%`} hint={`${k.total_attempts} completed attempt(s)`} icon={TrendingUp} tone={k.average_score >= 50 ? "emerald" : "rose"} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">Topic-Wise Student Accuracy</h2>
            <span className="text-xs text-slate-500">Red bars indicate topics below 50%</span>
          </div>
          <TopicAccuracyBar data={data.topic_performance} />
        </div>
        <div className="card p-5">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Pass / Fail Ratio</h2>
          <PassFailPie data={data.pass_fail} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-500" /> Students Needing Attention (&lt; 50%)
            </h2>
            <Link to="/instructor/analytics" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {data.at_risk_students.length === 0 ? (
            <p className="text-sm text-slate-400 py-8 text-center">No open &lt;50% alerts right now.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.at_risk_students.map((item) => (
                <div key={item.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">{item.student_name}</p>
                    <p className="text-xs text-slate-500 truncate">{item.course_code} · {item.topic_name}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-sm font-bold text-rose-600 tabular-nums">{item.topic_score_percentage}%</span>
                    <Badge status={item.priority} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-brand-600" /> Published Assessment Scores
            </h2>
            <Link to="/instructor/assessments" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              Manage <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {data.assessment_performance.length === 0 ? (
            <p className="text-sm text-slate-400 py-8 text-center">No published assessments yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.assessment_performance.map((a) => (
                <div key={a.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">{a.title}</p>
                    <p className="text-xs text-slate-500">{a.course__code} · {a.attempts_count} attempt(s)</p>
                  </div>
                  <span className={`text-sm font-bold tabular-nums ${a.avg_score < 50 ? "text-rose-600" : "text-emerald-600"}`}>
                    {a.avg_score}%
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
