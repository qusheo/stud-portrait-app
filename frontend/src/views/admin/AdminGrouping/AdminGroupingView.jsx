import { MatchingService, StudentService } from '@services';
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Checkbox } from 'antd';
import { Button, Empty, Loading, TabButton } from '../../../components';
import { StudentSearch } from '../AdminPortrait/AdminPortraitView';
import MatchedCard from './MatchedCard';
import MatchedStudentModal from './MatchedStudentModal';
import PersonDetailsModal from './PersonDetailsModal';
import TeacherSearch from './TeacherSearch';
import { flattenSourceValues } from './matchingIndicators';
import './AdminGroupingView.scss';

function SearchBar() {
    const [includeTeachers, setIncludeTeachers] = useState(false);
    const [includeStudents, setIncludeStudents] = useState(false);
    return (
        <div className="AdminGroupingView-searchBar">
            <div className="searchMode">
                <p>Искать среди</p> 
                <Checkbox checked={includeTeachers} onChange={(e) => setIncludeTeachers(e.target.checked)}/>
                <p>Преподавателей</p>
                <Checkbox checked={includeStudents} onChange={(e) => setIncludeStudents(e.target.checked)}/>
                <p>Студентов</p>
            </div>
        </div>
    );
}
function AdminGroupingView() {
    const location = useLocation();
    const initialStudentId = location.state?.studentId ?? null;

    const [isGroupingLoading, setGroupigLoading] = useState(false);
    const [activeTab, setActiveTab] = useState('student');
    const [selectedStudent, setSelectedStudent] = useState(initialStudentId ? { id: initialStudentId } : null);
    const [selectedTeacher, setSelectedTeacher] = useState(null);
    const [isDetailsOpen, setDetailsOpen] = useState(false);
    const [matchedStudents, setMatchedStudents] = useState([]);
    const [sourceValues, setSourceValues] = useState(null);
    const [selectedMatch, setSelectedMatch] = useState(null);

    const mainStudentId = selectedStudent?.id ?? null;
    const selectedPerson = activeTab === 'student' ? selectedStudent && { type: 'student', ...selectedStudent } : selectedTeacher && { type: 'teacher', ...selectedTeacher };

    useEffect(() => {
        if (!mainStudentId) {
            setMatchedStudents([]);
            setSourceValues(null);
            return;
        }

        let cancelled = false;

        const loadMatches = async () => {
            setGroupigLoading(true);

            try {
                const [matchData, portraitData] = await Promise.all([
                    MatchingService.getMatchingStudents({ studentId: mainStudentId, amount: 20 }),
                    StudentService.getStudentPortrait(mainStudentId)
                ]);

                if (cancelled) return;

                setMatchedStudents(matchData?.data?.students ?? []);
                setSourceValues(flattenSourceValues(portraitData?.data));
            } catch (e) {
                if (!cancelled) {
                    setMatchedStudents([]);
                    setSourceValues(null);
                }
            } finally {
                if (!cancelled) setGroupigLoading(false);
            }
        };

        loadMatches();

        return () => {
            cancelled = true;
        };
    }, [mainStudentId]);

    return (
        <div className="AdminGroupingView">
            <div className='AdminGroupingView-header'>
                <h1>Подбор</h1> 
                <div className="tab-buttons">
                    <TabButton text={'Студент'} onClick={() => setActiveTab('student')} isActive={activeTab === 'student'} />
                    <TabButton text={'Преподаватель'} onClick={() => setActiveTab('teacher')} isActive={activeTab === 'teacher'} />
                </div>
            </div>
            <SearchBar />
            {activeTab === 'student' ? (
                <StudentSearch initialStudentId={initialStudentId} onSelectStudent={(id) => setSelectedStudent({ id })} />
            ) : (
                <TeacherSearch onSelectTeacher={(teacher) => setSelectedTeacher({ id: teacher.id, name: teacher.name })} />
            )}
            {selectedPerson && (
                <div className="AdminGroupingView-selected">
                    <span className="AdminGroupingView-selectedLabel">Выбран:</span>
                    <span className="AdminGroupingView-selectedName">
                        {selectedPerson.type === 'student'
                            ? `Студент ID: ${selectedPerson.id}`
                            : selectedPerson.name || `Преподаватель ID: ${selectedPerson.id}`}
                    </span>
                    <Button text="Подробнее" onClick={() => setDetailsOpen(true)} />
                </div>
            )}
            {activeTab === 'student' && isGroupingLoading && <Loading title="Подбор студентов..." />}
            {activeTab === 'student' && !isGroupingLoading && mainStudentId && matchedStudents.length > 0 && (
                <div className="AdminGroupingView-matches">
                    {matchedStudents.map(student => (
                        <MatchedCard
                            key={student.studentId}
                            student={student}
                            sourceValues={sourceValues}
                            onSelect={setSelectedMatch}
                        />
                    ))}
                </div>
            )}
            {activeTab === 'student' && !isGroupingLoading && mainStudentId && matchedStudents.length === 0 && (
                <Empty title="Совпадений не найдено" />
            )}
            <MatchedStudentModal
                open={Boolean(selectedMatch)}
                student={selectedMatch}
                sourceValues={sourceValues}
                onClose={() => setSelectedMatch(null)}
            />
            <PersonDetailsModal
                open={isDetailsOpen}
                person={selectedPerson}
                onClose={() => setDetailsOpen(false)}
            />
        </div>
    );
}

export default AdminGroupingView;
