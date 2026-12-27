import React, { useEffect, useState } from "react";
import { Plus, UserPlus, Trash2, BookOpen } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, Modal, PageHeader, Spinner } from "../../components/common/UI";

export default function AdminCourses() {
  const [courses, setCourses] = useState([]);
  const [instructors, setInstructors] = useState([]);
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  const [courseModal, setCourseModal] = useState(false);
  const [courseForm, setCourseForm] = useState({ code: "", title: "", description: "", instructor: "" });

  const [enrollModalCourse, setEnrollModalCourse] = useState(null);
  const [enrollments, setEnrollments] = useState([]);
  const [selectedStudentId, setSelectedStudentId] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cRes, iRes, sRes] = await Promise.all([
        api.get("/admin/courses/"),
        api.get("/admin/users/", { params: { role: "INSTRUCTOR", page_size: 100 } }),
        api.get("/admin/users/", { params: { role: "STUDENT", page_size: 100 } }),
      ]);
      setCourses(unwrapList(cRes.data));
      const instList = unwrapList(iRes.data);
      setInstructors(instList);
      setStudents(unwrapList(sRes.data));
      if (instList.length && !courseForm.instructor) {
        setCourseForm((f) => ({ ...f, instructor: instList[0].id }));
      }
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createCourse = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/courses/", courseForm);
      setMsg({ type: "success", text: `Course ${courseForm.code} created.` });
      setCourseModal(false);
      setCourseForm({ code: "", title: "", description: "", instructor: instructors[0]?.id || "" });
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const openEnrollModal = async (course) => {
    setEnrollModalCourse(course);
    setSelectedStudentId("");
    try {
      const { data } = await api.get(`/admin/courses/${course.id}/enrollments/`);
      setEnrollments(data);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleEnroll = async () => {
    if (!selectedStudentId || !enrollModalCourse) return;
    try {
      await api.post(`/admin/courses/${enrollModalCourse.id}/enrollments/`, { student: selectedStudentId });
      const { data } = await api.get(`/admin/courses/${enrollModalCourse.id}/enrollments/`);
      setEnrollments(data);
      setSelectedStudentId("");
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleDrop = async (studentId) => {
    try {
      await api.delete(`/admin/courses/${enrollModalCourse.id}/enrollments/`, { data: { student: studentId } });
      const { data } = await api.get(`/admin/courses/${enrollModalCourse.id}/enrollments/`);
      setEnrollments(data);
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  if (loading) return <Spinner label="Loading courses..." />;

  const activeEnrolledIds = new Set(enrollments.filter((e) => e.status === "ACTIVE").map((e) => e.student));
  const availableStudents = students.filter((s) => !activeEnrolledIds.has(s.id));

  return (
    <div>
      <PageHeader
        title="Courses & Enrollments"
        subtitle="Create courses, assign instructors, and manage student access."
        actions={
          <button onClick={() => setCourseModal(true)} className="btn-primary">
            <Plus className="w-4 h-4" /> New Course
          </button>
        }
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {courses.map((c) => (
          <div key={c.id} className="card p-5 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-start justify-between gap-2">
                <Badge status="INSTRUCTOR">{c.code}</Badge>
                <Badge status={c.is_active ? "ACTIVE" : "ARCHIVED"}>{c.is_active ? "Active" : "Inactive"}</Badge>
              </div>
              <h3 className="mt-3 text-lg font-bold text-slate-900">{c.title}</h3>
              <p className="mt-1 text-sm text-slate-500 line-clamp-2">{c.description || "No description."}</p>
              <p className="mt-3 text-xs font-medium text-slate-600">
                Instructor: <span className="text-slate-900">{c.instructor_name}</span>
              </p>
            </div>

            <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <div className="flex gap-3">
                <span><strong className="text-slate-900">{c.student_count}</strong> Students</span>
                <span><strong className="text-slate-900">{c.topic_count}</strong> Topics</span>
                <span><strong className="text-slate-900">{c.assessment_count}</strong> Tests</span>
              </div>
              <button onClick={() => openEnrollModal(c)} className="inline-flex items-center gap-1 font-semibold text-brand-600 hover:text-brand-700">
                <UserPlus className="w-3.5 h-3.5" /> Enrollments
              </button>
            </div>
          </div>
        ))}
      </div>

      <Modal open={courseModal} onClose={() => setCourseModal(false)} title="Create Course">
        <form onSubmit={createCourse} className="space-y-4">
          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label className="label-text">Code</label>
              <input className="input-field" required placeholder="CS305" value={courseForm.code} onChange={(e) => setCourseForm({ ...courseForm, code: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="label-text">Course Title</label>
              <input className="input-field" required placeholder="Operating Systems" value={courseForm.title} onChange={(e) => setCourseForm({ ...courseForm, title: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label-text">Assign Instructor</label>
            <select className="input-field" required value={courseForm.instructor} onChange={(e) => setCourseForm({ ...courseForm, instructor: e.target.value })}>
              <option value="">Select instructor...</option>
              {instructors.map((i) => (
                <option key={i.id} value={i.id}>{i.full_name} ({i.email})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label-text">Description</label>
            <textarea className="input-field" rows={3} value={courseForm.description} onChange={(e) => setCourseForm({ ...courseForm, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCourseModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Course</button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(enrollModalCourse)}
        onClose={() => setEnrollModalCourse(null)}
        title={`Enrollments — ${enrollModalCourse?.code} ${enrollModalCourse?.title}`}
        maxWidth="max-w-xl"
      >
        <div className="space-y-4">
          <div className="flex gap-2">
            <select className="input-field flex-1" value={selectedStudentId} onChange={(e) => setSelectedStudentId(e.target.value)}>
              <option value="">Select student to enroll...</option>
              {availableStudents.map((s) => (
                <option key={s.id} value={s.id}>{s.full_name} ({s.email})</option>
              ))}
            </select>
            <button onClick={handleEnroll} disabled={!selectedStudentId} className="btn-primary shrink-0">
              <UserPlus className="w-4 h-4" /> Enroll
            </button>
          </div>

          <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
            {enrollments.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-500 flex flex-col items-center gap-1">
                <BookOpen className="w-5 h-5 text-slate-300" />
                No students enrolled yet.
              </div>
            ) : (
              enrollments.map((en) => (
                <div key={en.id} className="px-4 py-3 flex items-center justify-between text-sm bg-white">
                  <div>
                    <p className="font-semibold text-slate-900">{en.student_name}</p>
                    <p className="text-xs text-slate-500">{en.student_email} {en.student_roll_number ? `· ${en.student_roll_number}` : ""}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge status={en.status} />
                    {en.status === "ACTIVE" && (
                      <button onClick={() => handleDrop(en.student)} className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50" title="Drop">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
