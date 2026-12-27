import React, { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Lightbulb, Lock, XCircle } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { Alert, Badge, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentResultDetail() {
  const { id } = useParams();
  const location = useLocation();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get(`/student/results/${id}/`)
      .then((res) => setData(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <Spinner label="Loading result details..." />;
  if (error) return <Alert type="error" message={error} />;
  if (!data) return null;

  return (
    <div>
      <Link to="/student/results" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-brand-600 mb-3">
        <ArrowLeft className="w-4 h-4" /> Back to Results
      </Link>

      {location.state?.autoSubmitted && (
        <div className="mb-4">
          <Alert type="warning" message="Time expired — your assessment was automatically submitted and graded on the server." />
        </div>
      )}

      <PageHeader
        title={data.assessment_title}
        subtitle={`${data.course_code} — ${data.course_title}`}
        actions={<Badge status={data.status} />}
      />

      {!data.results_visible ? (
        <div className="card p-10 text-center max-w-xl mx-auto">
          <div className="w-14 h-14 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto mb-4">
            <Lock className="w-7 h-7" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">Results Pending Release</h2>
          <p className="mt-2 text-sm text-slate-600">{data.message}</p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Score Banner */}
          <div className="card p-6 grid grid-cols-1 sm:grid-cols-4 gap-4 items-center">
            <div className="sm:col-span-2">
              <Badge status={data.is_passed ? "PASSED" : "HIGH"}>
                {data.is_passed ? "Assessment Passed" : "Below Passing Marks"}
              </Badge>
              <p className="mt-3 text-4xl font-extrabold text-slate-900 tabular-nums">
                {data.percentage}%
              </p>
              <p className="text-sm text-slate-500 mt-1">
                {data.obtained_marks} of {data.total_marks} marks · Passing: {data.passing_marks}
              </p>
            </div>
            <div className="sm:col-span-2 space-y-2.5">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Topic Breakdown</p>
              {data.topic_breakdown.map((t) => (
                <div key={t.topic_id}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="font-semibold text-slate-800">{t.topic_name}</span>
                    <span className={`font-bold ${t.needs_attention ? "text-rose-600" : "text-emerald-600"}`}>
                      {t.correct}/{t.total} ({t.percentage}%)
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${t.needs_attention ? "bg-rose-500" : "bg-emerald-500"}`}
                      style={{ width: `${t.percentage}%` }}
                    />
                  </div>
                </div>
              ))}
              {data.topic_breakdown.some((t) => t.needs_attention) && (
                <Link to="/student/recommendations" className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-600 hover:underline pt-1">
                  <Lightbulb className="w-3.5 h-3.5" /> View generated study recommendations for weak topics →
                </Link>
              )}
            </div>
          </div>

          {/* Question-by-Question Review */}
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Detailed Answer Review</h2>
            {data.questions.map((q, idx) => (
              <div key={q.id} className="card p-5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-slate-500">Q{idx + 1}</span>
                    <Badge status="DRAFT">{q.topic_name}</Badge>
                  </div>
                  <span className={`inline-flex items-center gap-1 text-xs font-bold ${q.is_correct ? "text-emerald-600" : "text-rose-600"}`}>
                    {q.is_correct ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                    {q.marks_awarded} / {q.marks}
                  </span>
                </div>
                <p className="text-sm font-semibold text-slate-900">{q.question_text}</p>
                <div className="grid sm:grid-cols-2 gap-2 text-sm">
                  {["A", "B", "C", "D"].map((letter) => {
                    const text = q[`option_${letter.toLowerCase()}`];
                    const isCorrect = q.correct_option === letter;
                    const isSelected = q.selected_option === letter;
                    let cls = "border-slate-200 bg-slate-50/40 text-slate-700";
                    if (isCorrect) cls = "border-emerald-400 bg-emerald-50 text-emerald-900 font-semibold";
                    else if (isSelected && !isCorrect) cls = "border-rose-400 bg-rose-50 text-rose-900 font-semibold";

                    return (
                      <div key={letter} className={`rounded-lg border px-3 py-2 flex items-center justify-between gap-2 ${cls}`}>
                        <span className="flex items-center gap-2">
                          <strong className="text-xs">{letter}.</strong>
                          <span>{text}</span>
                        </span>
                        {isCorrect && <span className="text-[10px] font-bold uppercase text-emerald-700">Correct</span>}
                        {isSelected && !isCorrect && <span className="text-[10px] font-bold uppercase text-rose-700">Yours</span>}
                      </div>
                    );
                  })}
                </div>
                {q.explanation && (
                  <p className="text-xs text-slate-600 bg-indigo-50/60 border border-indigo-100 rounded-lg px-3 py-2">
                    <strong>Explanation:</strong> {q.explanation}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
