import { Navigate, Outlet, useParams } from 'react-router-dom';

import { RESULT_PROFILES } from '@constants';

import { useUserStore } from '../store/userStore.js';

/**
 * @description Пропускает только собственную страницу пользователя.
 * Попытка открыть чужой профиль или некорректный адрес в /user/
 * переадресует на собственную страницу вошедшего.
 */
export default function UserSelfGuard() {
    const { userId, reportType } = useParams();
    const participantId = useUserStore(state => state.participantId);

    if (participantId == null) {
        return <Navigate to="/" replace />;
    }

    const selfBase = `/user/${participantId}`;
    const validReportType = reportType && RESULT_PROFILES[reportType];

    if (String(participantId) !== userId) {
        return (
            <Navigate
                to={validReportType ? `${selfBase}/report/${reportType}` : selfBase}
                replace
            />
        );
    }

    if (reportType && !validReportType) {
        return <Navigate to={selfBase} replace />;
    }

    return <Outlet />;
}
