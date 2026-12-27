import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Award, ChevronRight, Lock } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentResults() {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/student/results/")
      .then((res) => setResults(unwrapList(res.data)))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading your results..." />;

  return (
    <div>
      <PageHeader
        title="Assessment Results"
        subtitle="Scores and answer explanations appear once grading finishes and results are released."
      />

      {error && <div className="mb-4"><Alert type="error" message={error} /></div>}

      {results.length === 0 ? (
        <EmptyState icon={Award} title="No completed assessments yet" description="Attempt a published assessment to view your scorecard here." />
      ) : (
        <div className="space-y-3">
          {results.map((r) => (
            <Link
              key={r.id}
              to={`/student/results/${r.id}`}
              className="card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:border-brand-300 transition block"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge status="STUDENT">{r.course_code}</Badge>
                  <Badge status={r.status} />
                  {r.results_visible ? (
                    <Badge status={r.is_passed ? "PASSED" : "HIGH"}>
                      {r.is_passed ? "Passed" : "Needs Review"}
                    </Badge>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700 bg-amber-50 border border-amber-200 rounded-full px-2.5 py-0.5">
                      <Lock className="w-3 h-3" /> Pending Instructor Release
                    </span>
                  )}
                </div>
                <h3 className="text-base font-bold text-slate-900">{r.assessment_title}</h3>
                <p className="text-xs text-slate-500">
                  Submitted {r.submitted_at ? new Date(r.submitted_at).toLocaleString() : "—"}
                </p>
              </div>

              <div className="flex items-center gap-4">
                {r.results_visible ? (
                  <div className="text-right">
                    <p className={`text-xl font-extrabold tabular-nums ${r.percentage < 50 ? "text-rose-600" : "text-emerald-600"}`}>
                      {r.percentage}%
                    </p>
                    <p className="text-xs text-slate-500">{r.obtained_marks} / {r.total_marks} marks</p>
                  </div>
                ) : (
                  <span className="text-xs font-medium text-slate-400">Hidden</span>
                )}
                <ChevronRight className="w-5 h-5 text-slate-400" />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
