import { useState } from 'react';
import { Select } from 'antd';

import Api from '../../api';
import GradesUploadService from '@services/GradesUploadService';
import RsvResultsUploadService from '@services/RsvResultsUploadService';
import TeachersUploadService from '@services/TeachersUploadService';

import FlexRow from '@components/FlexRow';
import LabelledBox from '@components/LabelledBox';
import Button from '@components/ui/Button';
import FileInput from '@components/ui/FileInput';
import { toast } from 'react-toastify';

import './UploadView.scss';

const UPLOAD_TYPES = [
    {
        value: 'rsv',
        label: 'Результаты РСВ-тестирования',
        service: RsvResultsUploadService,
        upload: file => RsvResultsUploadService.uploadRsvResults(file)
    },
    {
        value: 'grades',
        label: 'Оценки успеваемости',
        service: GradesUploadService,
        upload: file => GradesUploadService.uploadGrades(file)
    },
    {
        value: 'teachers',
        label: 'Преподаватели',
        service: TeachersUploadService,
        upload: file => TeachersUploadService.uploadTeachers(file)
    }
];

function formatResult(result) {
    const parts = [];
    if (result.created !== undefined) parts.push(`создано: ${result.created}`);
    if (result.updated !== undefined) parts.push(`обновлено: ${result.updated}`);
    if (result.mapped !== undefined) parts.push(`связей ФИО→ID: ${result.mapped}`);
    if (result.participants_created !== undefined) parts.push(`новых участников: ${result.participants_created}`);
    if (result.skipped) parts.push(`пропущено: ${result.skipped}`);
    return parts.join(', ');
}

function UploadView() {
    const [uploadType, setUploadType] = useState('rsv');
    const [selectedFile, setSelectedFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [uploadResult, setUploadResult] = useState(null);

    const currentType = UPLOAD_TYPES.find(type => type.value === uploadType);

    const handleDownloadTemplate = () => {
        Api.getUploadTemplate(uploadType)
            .then(response => {
                if (!response.ok) throw new Error();
                return response.blob();
            })
            .then(blob => {
                const url = URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = `template_${uploadType}.xlsx`;
                link.click();
                URL.revokeObjectURL(url);
                toast.success('Шаблон загружен');
            })
            .catch(() => toast.error('Не удалось скачать шаблон'));
    };

    const handleFileChange = files => {
        const file = files[0] ?? null;
        if (file && !/\.(xlsx|xls)$/i.test(file.name)) {
            setSelectedFile(null);
            setUploadResult(null);
            const fileInput = document.getElementById('upload-excel-file');
            if (fileInput) fileInput.value = '';
            toast.error('Поддерживаются только файлы .xlsx и .xls');
            return;
        }
        setSelectedFile(file);
        setUploadResult(null);
    };

    const handleUpload = () => {
        if (!selectedFile || !currentType) return;
        setUploading(true);

        currentType
            .upload(selectedFile)
            .then(result => {
                toast.success('Данные успешно загружены');
                setUploadResult(result);
                setSelectedFile(null);
                const fileInput = document.getElementById('upload-excel-file');
                if (fileInput) fileInput.value = '';
            })
            .catch(() => toast.error('Не удалось загрузить файл'))
            .finally(() => setUploading(false));
    };

    return (
        <div className="UploadView">
            <h2>Загрузка данных</h2>

            <FlexRow>
                <LabelledBox label="Тип данных">
                    <Select
                        className="upload-type-select"
                        value={uploadType}
                        onChange={value => {
                            setUploadType(value);
                            setSelectedFile(null);
                            setUploadResult(null);
                        }}
                        options={UPLOAD_TYPES.map(type => ({ value: type.value, label: type.label }))}
                    />
                </LabelledBox>

                <LabelledBox label="Выбор файла">
                    <FileInput
                        style={{ width: 200 }}
                        id="upload-excel-file"
                        accept=".xlsx, .xls"
                        onChange={handleFileChange}
                        disabled={uploading}
                    />
                </LabelledBox>
                {/* <div className="upload-file-name">{selectedFile?.name}</div> */}
                <div style={{ display: 'flex', marginLeft: 10, marginTop: 20 }}>
                <Button
                    text={uploading ? 'Загрузка...' : 'Загрузить'}
                    onClick={handleUpload}
                    disabled={uploading || !selectedFile}
                    type="accept"
                /></div>
            </FlexRow>
			<div className="download-template" onClick={handleDownloadTemplate}>
                Скачать шаблон
            </div>

            {uploadResult && <div className="success-banner">Загрузка завершена: {formatResult(uploadResult)}</div>}
        </div>
    );
}

export default UploadView;
