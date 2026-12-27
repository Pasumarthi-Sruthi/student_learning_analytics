import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, ExternalLink, Lightbulb, Sparkles } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentRecommendations() {
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const params = statusFilter ? { status: statusFilter } : {};
      const { data } = await api.get("/student/recommendations/", { params });
      setItems(unwrapList(data));
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const toggleStatus = async (rec) => {
    const next = rec.status === "COMPLETED" ? "OPEN" : "COMPLETED";
    try {
      await api.patch(`/student/recommendations/${rec.id}/`, { status: next });
      setMsg({
        type: "success",
        text: next === "COMPLETED" ? "Marked recommendation as completed!" : "Reopened recommendation.",
      });
      load();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div>
      <PageHeader
        title="Personalized Learning Recommendations"
        subtitle="Generated automatically whenever you score below 50% in any topic, linked to your course materials."
        actions={
          <select className="input-field w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="COMPLETED">Completed</option>
            <option value="RESOLVED">Resolved</option>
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
      ) : items.length === 0 ? (
        <EmptyState
          icon={Lightbulb}
          title="No recommendations right now"
          description="Great work! You have no open topics below the 50% threshold matching this filter."
        />
      ) : (
        <div className="space-y-4">
          {items.map((rec) => (
            <div key={rec.id} className="card p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge status="STUDENT">{rec.course_code}</Badge>
                  <Badge status={rec.priority} />
                  <Badge status={rec.status} />
                </div>
                <span className="text-lg font-extrabold text-rose-600 tabular-nums">
                  {rec.topic_score_percentage}%
                </span>
              </div>

              <div>
                <h3 className="text-base font-bold text-slate-900">{rec.topic_name}</h3>
                <p className="text-sm text-slate-600 mt-1">{rec.reason}</p>
              </div>

              <div className="rounded-xl bg-amber-50 border border-amber-200/80 px-4 py-3 text-sm text-amber-950">
                <strong className="text-amber-900">Recommended Action:</strong> {rec.action_text}
              </div>

              <div className="pt-2 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  {rec.material_url && (
                    <a
                      href={rec.material_url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-secondary text-xs"
                    >
                      <ExternalLink className="w-3.5 h-3.5" /> Study: {rec.material_title}
                    </a>
                  )}
                  <Link to="/student/request-test" className="btn-secondary text-xs">
                    <Sparkles className="w-3.5 h-3.5" /> Request Easy Practice Test
                  </Link>
                </div>

                {rec.status !== "RESOLVED" && (
                  <button onClick={() => toggleStatus(rec)} className={rec.status === "COMPLETED" ? "btn-secondary text-xs" : "btn-success text-xs"}>
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {rec.status === "COMPLETED" ? "Mark Open Again" : "Mark Completed"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
