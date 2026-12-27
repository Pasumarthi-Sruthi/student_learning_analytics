import React, { useEffect, useState } from "react";
import { Download, Users } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function InstructorAnalytics() {
  const [courses, setCourses] = useState([]);
  const [selectedCourse, setSelectedCourse] = useState("");
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/instructor/courses/")
      .then((res) => {
        const list = unwrapList(res.data);
        setCourses(list);
        if (list.length) setSelectedCourse(list[0].id);
      })
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedCourse) return;
    api
      .get(`/instructor/courses/${selectedCourse}/students/`)
      .then((res) => setStudents(res.data))
      .catch((err) => setError(getApiErrorMessage(err)));
  }, [selectedCourse]);

  const exportCsv = async () => {
    try {
      const resp = await api.get("/instructor/reports/export/", {
        params: selectedCourse ? { course: selectedCourse } : {},
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([resp.data]));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", "course_student_report.csv");
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  if (loading) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Student Performance Roster"
        subtitle="Track enrolled student averages and spot learners scoring below 50%."
        actions={
          <>
            <select className="input-field w-64" value={selectedCourse} onChange={(e) => setSelectedCourse(e.target.value)}>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
              ))}
            </select>
            <button onClick={exportCsv} className="btn-secondary">
              <Download className="w-4 h-4" /> Export CSV
            </button>
          </>
        }
      />

      {error && <div className="mb-4"><Alert type="error" message={error} /></div>}

      {students.length === 0 ? (
        <EmptyState icon={Users} title="No enrolled students" description="Students enrolled in this course will appear here." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3">Student</th>
                  <th className="px-5 py-3">Roll No</th>
                  <th className="px-5 py-3">Department</th>
                  <th className="px-5 py-3">Attempts</th>
                  <th className="px-5 py-3">Average Score</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.map((s) => (
                  <tr key={s.student_id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5">
                      <p className="font-semibold text-slate-900">{s.full_name}</p>
                      <p className="text-xs text-slate-500">{s.email}</p>
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">{s.roll_number || "—"}</td>
                    <td className="px-5 py-3.5 text-slate-600">{s.department || "—"}</td>
                    <td className="px-5 py-3.5 font-medium text-slate-900">{s.attempt_count}</td>
                    <td className="px-5 py-3.5">
                      {s.average_percentage !== null ? (
                        <span className={`font-bold tabular-nums ${s.average_percentage < 50 ? "text-rose-600" : "text-emerald-600"}`}>
                          {s.average_percentage}%
                        </span>
                      ) : (
                        <span className="text-slate-400">No attempts</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      {s.average_percentage === null ? (
                        <Badge status="DRAFT">Pending</Badge>
                      ) : s.at_risk ? (
                        <Badge status="HIGH">Needs Attention</Badge>
                      ) : (
                        <Badge status="PASSED">On Track</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
