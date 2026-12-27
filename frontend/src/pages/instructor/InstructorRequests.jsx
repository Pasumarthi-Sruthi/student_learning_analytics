import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardCheck, Sparkles, XCircle } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function InstructorRequests() {
  const navigate = useNavigate();
  const [requests, setRequests] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [msg, setMsg] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const params = statusFilter ? { status: statusFilter } : {};
      const { data } = await api.get("/instructor/requests/", { params });
      setRequests(unwrapList(data));
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const handleGenerate = async (reqItem) => {
    setBusyId(reqItem.id);
    setMsg(null);
    try {
      const { data } = await api.post(`/instructor/requests/${reqItem.id}/generate/`);
      setMsg({ type: "success", text: `${data.detail} (provider: ${data.provider})` });
      navigate(`/instructor/assessments/${data.assessment_id}/review`);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
      load();
    } finally {
      setBusyId(null);
    }
  };

  const handleReject = async (reqItem) => {
    const reason = window.prompt("Optional rejection reason for the student:", "Covered in upcoming scheduled exam.");
    if (reason === null) return;
    setBusyId(reqItem.id);
    try {
      await api.post(`/instructor/requests/${reqItem.id}/reject/`, { reason });
      setMsg({ type: "success", text: "Request rejected." });
      load();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Student AI Assessment Requests"
        subtitle="Review student-requested tests. AI drafts always pass through instructor review before publishing."
        actions={
          <select className="input-field w-52" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="PENDING_REVIEW">Pending Review</option>
            <option value="GENERATION_FAILED">AI Failed</option>
            <option value="PUBLISHED">Published</option>
            <option value="REJECTED">Rejected</option>
          </select>
        }
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      {loading ? (
        <Spinner />
      ) : requests.length === 0 ? (
        <EmptyState icon={Sparkles} title="No student requests found" description="When students request topic practice tests, they will appear here with AI-generated drafts." />
      ) : (
        <div className="space-y-4">
          {requests.map((r) => (
            <div key={r.id} className="card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-1.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge status="INSTRUCTOR">{r.course_code}</Badge>
                  <Badge status={r.difficulty} />
                  <Badge status={r.status} />
                </div>
                <h3 className="text-base font-bold text-slate-900">{r.topic_name}</h3>
                <p className="text-sm text-slate-600">
                  Requested by <strong>{r.student_name}</strong> ({r.student_email}) · {r.question_count} questions · {r.duration_minutes} mins
                </p>
                {r.notes && <p className="text-xs text-slate-500 italic">Note: “{r.notes}”</p>}
                {r.ai_error && <p className="text-xs text-rose-600">AI Error: {r.ai_error}</p>}
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {r.generated_assessment_id && (
                  <button
                    onClick={() => navigate(`/instructor/assessments/${r.generated_assessment_id}/review`)}
                    className="btn-primary text-xs"
                  >
                    <ClipboardCheck className="w-4 h-4" /> Review Questions
                  </button>
                )}
                {r.status !== "PUBLISHED" && r.status !== "REJECTED" && (
                  <>
                    <button
                      onClick={() => handleGenerate(r)}
                      disabled={busyId === r.id}
                      className="btn-secondary text-xs"
                    >
                      <Sparkles className="w-4 h-4" />
                      {busyId === r.id ? "Generating..." : r.generated_assessment_id ? "Add More AI Qs" : "Generate AI"}
                    </button>
                    <button
                      onClick={() => handleReject(r)}
                      disabled={busyId === r.id}
                      className="btn-secondary text-xs text-rose-600 border-rose-200 hover:bg-rose-50"
                    >
                      <XCircle className="w-4 h-4" /> Reject
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
