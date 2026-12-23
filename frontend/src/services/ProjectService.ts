import Api from '../api.js';
import BaseService from './BaseService.js';

type ProjectQuery = {
    q?: string;
    limit?: number;
    offset?: number;
};

type PresetQuery = {
    projectId?: number;
    theme?: string;
};

class ProjectService extends BaseService {
    getProjects(query?: ProjectQuery) {
        return this.request(() => Api.getProjects(query), 'Ошибка загрузки проектов');
    }

    /** Пресет требований К–М–Ц по проекту или теме (ровно один параметр) */
    getProjectPresets(query: PresetQuery) {
        return this.request(() => Api.getProjectPresets(query), 'Не удалось загрузить требования. Задайте их вручную.');
    }

    analyzePassport(file: File) {
        return this.request(() => Api.analyzeProjectPassport(file), 'Не удалось прочитать паспорт проекта');
    }

    analyzeFreeTopic(input: Parameters<typeof Api.analyzeProjectTopic>[0]) {
        return this.request(() => Api.analyzeProjectTopic(input), 'Не удалось проанализировать тему проекта');
    }
}

export default new ProjectService();
