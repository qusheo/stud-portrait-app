import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { TeacherService } from '@services';
import { defaultQueryOptions } from '@utils/queryConfig';
import LoadingSpinner from '@components/ui/LoadingSpinner';

const MAX_RESULTS = 20;

function TeacherSearch({ onSelectTeacher }) {
    const [searchTerm, setSearchTerm] = useState('');
    const [isDropdownOpen, setIsDropdownOpen] = useState(false);

    const { data, isPending } = useQuery({
        queryKey: ['teachers-table'],
        queryFn: () => TeacherService.getTeachersTable(),
        ...defaultQueryOptions
    });

    const term = searchTerm.trim().toLowerCase();

    const teachers =
        term.length >= 2
            ? (data?.data ?? [])
                  .filter(teacher =>
                      [teacher.name, teacher.position, teacher.institution].some(value =>
                          value?.toLowerCase().includes(term)
                      )
                  )
                  .slice(0, MAX_RESULTS)
            : [];

    const handleSelectTeacher = teacher => {
        setIsDropdownOpen(false);
        setSearchTerm('');
        onSelectTeacher(teacher);
    };

    return (
        <div className="student-search">
            <div className="search-label">Поиск преподавателя:</div>

            <div className="search-container">
                <input
                    type="text"
                    className="search-input"
                    placeholder="Введите ФИО, должность или организацию..."
                    value={searchTerm}
                    onChange={e => {
                        setSearchTerm(e.target.value);
                        setIsDropdownOpen(true);
                    }}
                />

                {isPending && <LoadingSpinner small />}

                {isDropdownOpen && teachers.length > 0 && (
                    <div className="search-results">
                        {teachers.map(teacher => (
                            <div
                                key={teacher.id}
                                className="search-result-item"
                                onClick={() => handleSelectTeacher(teacher)}
                            >
                                <div className="result-rsv">{teacher.name}</div>

                                <div className="result-info">
                                    {[teacher.position, teacher.institution].filter(Boolean).join(' • ')}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

export default TeacherSearch;
