import Api from '../api.js';
import BaseService from './BaseService.js';

type ProjectQuery = {
    q?: string;
    limit?: number;
    offset?: number;
};

class ProjectService extends BaseService {
    getProjects(query?: ProjectQuery) {
        return this.request(() => Api.getProjects(query), 'Ошибка загрузки проектов');
    }
}

export default new ProjectService();
