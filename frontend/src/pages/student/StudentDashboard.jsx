import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Award, BookOpen, CheckCircle2, FileQuestion, Lightbulb, Sparkles, TrendingUp } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { ScoreTrendLine, TopicAccuracyBar } from "../../components/charts/Charts";
import { Alert, PageHeader, Spinner, StatCard } from "../../components/common/UI";

export default function StudentDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/student/analytics/overview/")
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading your learning analytics..." />;
  if (error) return <Alert type="error" message={error} />;

  const k = data.kpis;

  return (
    <div>
      <PageHeader
        title="My Learning Dashboard"
        subtitle="Track progress across your enrolled courses, score trends, and personalized recommendations."
        actions={
          <>
            <Link to="/student/request-test" className="btn-secondary">
              <Sparkles className="w-4 h-4" /> Request AI Test
            </Link>
            <Link to="/student/assessments" className="btn-primary">
              <FileQuestion className="w-4 h-4" /> Take Assessment
            </Link>
          </>
        }
      />

      {k.open_recommendations > 0 && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-rose-100 text-rose-600 flex items-center justify-center shrink-0">
              <Lightbulb className="w-5 h-5" />
            </div>
            <div>
              <p className="text-sm font-bold text-rose-900">
                {k.open_recommendations} Personalized Recommendation{k.open_recommendations > 1 ? "s" : ""} Available
              </p>
              <p className="text-xs text-rose-700 mt-0.5">
                You scored below 50% in {k.weak_topics || k.open_recommendations} topic(s). Review recommended course materials to boost mastery.
              </p>
            </div>
          </div>
          <Link to="/student/recommendations" className="btn-danger text-xs shrink-0">
            View Study Plan <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <StatCard label="Enrolled Courses" value={k.enrolled_courses} icon={BookOpen} tone="indigo" />
        <StatCard label="Available Tests" value={k.available_assessments} hint={`${k.completed_attempts} completed`} icon={FileQuestion} tone="sky" />
        <StatCard label="Average Score" value={`${k.average_score}%`} hint={`${k.released_results} released result(s)`} icon={TrendingUp} tone={k.average_score >= 50 ? "emerald" : "rose"} />
        <StatCard label="Passed Assessments" value={k.passed_count} icon={CheckCircle2} tone="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">Score Trend Over Time</h2>
            <Link to="/student/results" className="text-xs font-semibold text-brand-600 hover:underline flex items-center gap-1">
              <Award className="w-3.5 h-3.5" /> All Results
            </Link>
          </div>
          <ScoreTrendLine data={data.score_trend} />
        </div>
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">Topic-Wise Mastery</h2>
            <span className="text-xs text-slate-500">Below 50% triggers study recs</span>
          </div>
          <TopicAccuracyBar data={data.topic_accuracy} />
        </div>
      </div>
    </div>
  );
}
