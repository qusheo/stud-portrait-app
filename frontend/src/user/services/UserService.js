
import Api from '../../api.js';

class UserService {
    async getPermissions() {
        const response = await Api.getUserPermissions();
        const data = await response.json().catch(() => null);

        if (!response.ok) {
            const error = new Error(
                data?.message || 'Не удалось загрузить права доступа'
            );
            // Статус нужен стору: 401/403 — реальный выход,
            // остальное — недоступность бэкенда.
            error.status = response.status;
            throw error;
        }

        return data;
    }
}

export default new UserService();
