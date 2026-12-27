import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Award, Clock, FileQuestion, PlayCircle, RotateCcw } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentAssessments() {
  const navigate = useNavigate();
  const [assessments, setAssessments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [startingId, setStartingId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/student/assessments/")
      .then((res) => setAssessments(unwrapList(res.data)))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleStart = async (asm) => {
    setStartingId(asm.id);
    setError("");
    try {
      const { data } = await api.post(`/student/assessments/${asm.id}/start/`);
      navigate(`/student/attempts/${data.attempt_id}`, { state: { initialData: data } });
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setStartingId(null);
    }
  };

  if (loading) return <Spinner label="Loading published assessments..." />;

  return (
    <div>
      <PageHeader
        title="Published Assessments"
        subtitle="Only instructor-approved and published MCQ assessments for your enrolled courses appear here."
      />

      {error && <div className="mb-4"><Alert type="error" message={error} onClose={() => setError("")} /></div>}

      {assessments.length === 0 ? (
        <EmptyState icon={FileQuestion} title="No assessments available" description="Request an AI practice test or check back after your instructor publishes one." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {assessments.map((a) => {
            const att = a.my_attempt;
            const inProgress = att?.status === "IN_PROGRESS";
            const done = att && !inProgress;

            return (
              <div key={a.id} className="card p-5 flex flex-col justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-2.5">
                    <Badge status="STUDENT">{a.course_code}</Badge>
                    <Badge status={a.difficulty} />
                    {a.release_mode === "MANUAL" && <Badge status="DRAFT">Instructor Release</Badge>}
                    {att && <Badge status={att.status} />}
                  </div>
                  <h3 className="text-lg font-bold text-slate-900">{a.title}</h3>
                  <p className="mt-1 text-sm text-slate-500">{a.description}</p>

                  <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> {a.duration_minutes} mins</span>
                    <span><strong>{a.question_count}</strong> Questions</span>
                    <span>Pass: <strong>{a.passing_marks}</strong> / {a.total_marks}</span>
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 flex items-center justify-between gap-3">
                  {done ? (
                    <>
                      <div className="text-xs">
                        {att.results_visible ? (
                          <span className={`font-bold ${att.is_passed ? "text-emerald-600" : "text-rose-600"}`}>
                            Score: {att.percentage}% ({att.is_passed ? "Passed" : "Needs Review"})
                          </span>
                        ) : (
                          <span className="text-amber-700 font-medium">Awaiting instructor release</span>
                        )}
                      </div>
                      <button
                        onClick={() => navigate(`/student/results/${att.id}`)}
                        className="btn-secondary text-xs"
                      >
                        <Award className="w-4 h-4" /> View Result
                      </button>
                    </>
                  ) : inProgress ? (
                    <button
                      onClick={() => navigate(`/student/attempts/${att.id}`)}
                      className="btn-primary w-full"
                    >
                      <RotateCcw className="w-4 h-4" /> Resume In-Progress Test
                    </button>
                  ) : (
                    <button
                      onClick={() => handleStart(a)}
                      disabled={startingId === a.id}
                      className="btn-primary w-full"
                    >
                      <PlayCircle className="w-4 h-4" />
                      {startingId === a.id ? "Starting..." : "Start Assessment"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
