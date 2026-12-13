import {
  FileText,
  FileSpreadsheet,
  Presentation,
  Image as ImageIcon,
  File,
} from 'lucide-react';

export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024; // 25 MB

export const SUPPORTED_EXTENSIONS = [
  '.pdf',
  '.doc',
  '.docx',
  '.ppt',
  '.pptx',
  '.xls',
  '.xlsx',
  '.jpg',
  '.jpeg',
  '.png',
  '.webp',
  '.txt',
  '.csv',
];

export const FILE_ACCEPT_STRING = SUPPORTED_EXTENSIONS.join(',');

export const SUPPORTED_FORMATS_LABEL =
  'PDF, DOC, DOCX, PPT, PPTX, XLS, XLSX, JPG, JPEG, PNG, WEBP, TXT, CSV';

const FORMAT_META = {
  '.pdf': {
    label: 'PDF',
    category: 'pdf',
    badgeClass: 'bg-rose-600 text-white',
    softBadgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
    Icon: FileText,
    inAppPreview: 'pdf',
  },
  '.doc': {
    label: 'DOC',
    category: 'word',
    badgeClass: 'bg-blue-600 text-white',
    softBadgeClass: 'bg-blue-50 text-blue-700 border-blue-200',
    Icon: FileText,
    inAppPreview: 'download',
  },
  '.docx': {
    label: 'DOCX',
    category: 'word',
    badgeClass: 'bg-blue-600 text-white',
    softBadgeClass: 'bg-blue-50 text-blue-700 border-blue-200',
    Icon: FileText,
    inAppPreview: 'download',
  },
  '.ppt': {
    label: 'PPT',
    category: 'powerpoint',
    badgeClass: 'bg-orange-600 text-white',
    softBadgeClass: 'bg-orange-50 text-orange-700 border-orange-200',
    Icon: Presentation,
    inAppPreview: 'download',
  },
  '.pptx': {
    label: 'PPTX',
    category: 'powerpoint',
    badgeClass: 'bg-orange-600 text-white',
    softBadgeClass: 'bg-orange-50 text-orange-700 border-orange-200',
    Icon: Presentation,
    inAppPreview: 'download',
  },
  '.xls': {
    label: 'XLS',
    category: 'excel',
    badgeClass: 'bg-emerald-600 text-white',
    softBadgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Icon: FileSpreadsheet,
    inAppPreview: 'download',
  },
  '.xlsx': {
    label: 'XLSX',
    category: 'excel',
    badgeClass: 'bg-emerald-600 text-white',
    softBadgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Icon: FileSpreadsheet,
    inAppPreview: 'download',
  },
  '.jpg': {
    label: 'JPG',
    category: 'image',
    badgeClass: 'bg-violet-600 text-white',
    softBadgeClass: 'bg-violet-50 text-violet-700 border-violet-200',
    Icon: ImageIcon,
    inAppPreview: 'image',
  },
  '.jpeg': {
    label: 'JPEG',
    category: 'image',
    badgeClass: 'bg-violet-600 text-white',
    softBadgeClass: 'bg-violet-50 text-violet-700 border-violet-200',
    Icon: ImageIcon,
    inAppPreview: 'image',
  },
  '.png': {
    label: 'PNG',
    category: 'image',
    badgeClass: 'bg-violet-600 text-white',
    softBadgeClass: 'bg-violet-50 text-violet-700 border-violet-200',
    Icon: ImageIcon,
    inAppPreview: 'image',
  },
  '.webp': {
    label: 'WEBP',
    category: 'image',
    badgeClass: 'bg-violet-600 text-white',
    softBadgeClass: 'bg-violet-50 text-violet-700 border-violet-200',
    Icon: ImageIcon,
    inAppPreview: 'image',
  },
  '.txt': {
    label: 'TXT',
    category: 'text',
    badgeClass: 'bg-slate-700 text-white',
    softBadgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    Icon: FileText,
    inAppPreview: 'external',
  },
  '.csv': {
    label: 'CSV',
    category: 'excel',
    badgeClass: 'bg-teal-600 text-white',
    softBadgeClass: 'bg-teal-50 text-teal-700 border-teal-200',
    Icon: FileSpreadsheet,
    inAppPreview: 'external',
  },
};

export function extractFileExtension(filename = '') {
  const clean = String(filename || '').split('?')[0].split('#')[0].trim();
  const dotIdx = clean.lastIndexOf('.');
  if (dotIdx <= 0) return '';
  return clean.slice(dotIdx).toLowerCase();
}

export function validateSelectedFile(file) {
  if (!file) return 'Please select a file.';
  const ext = extractFileExtension(file.name);
  if (!SUPPORTED_EXTENSIONS.includes(ext)) {
    return `Unsupported file type (${ext || 'unknown'}). Allowed: ${SUPPORTED_EXTENSIONS.join(', ')}`;
  }
  if (file.size === 0) {
    return 'Selected file cannot be empty.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return 'File exceeds the 25 MB maximum upload limit.';
  }
  return '';
}

export function getResourceFileMeta(resource) {
  const rawExt =
    (resource?.fileExtension && String(resource.fileExtension).toLowerCase()) ||
    extractFileExtension(resource?.fileName) ||
    extractFileExtension(resource?.fileUrl) ||
    (resource?.fileType ? `.${String(resource.fileType).toLowerCase()}` : '.pdf');

  const normalizedExt = rawExt.startsWith('.') ? rawExt : `.${rawExt}`;
  const matched = FORMAT_META[normalizedExt];
  if (matched) {
    return { extension: normalizedExt, ...matched };
  }

  return {
    extension: normalizedExt || '',
    label: (resource?.fileType || 'FILE').toUpperCase(),
    category: 'other',
    badgeClass: 'bg-slate-700 text-white',
    softBadgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    Icon: File,
    inAppPreview: 'download',
  };
}

export async function downloadResourceFile(resource) {
  if (!resource) return;
  const meta = getResourceFileMeta(resource);
  const targetName =
    resource.fileName || `${resource.cacheKey || 'resource'}${meta.extension || '.pdf'}`;

  if (resource.fileUrl) {
    try {
      const resp = await fetch(resource.fileUrl);
      if (resp.ok) {
        const blob = await resp.blob();
        const blobUrl = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = blobUrl;
        link.download = targetName;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(blobUrl);
        return;
      }
    } catch {
      // Fall back to direct anchor navigation if fetch is unavailable
    }

    const a = document.createElement('a');
    a.href = resource.fileUrl;
    a.download = targetName;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.click();
    return;
  }

  const content = [
    `CAMPUSHUB ACADEMIC RESOURCE`,
    `===========================`,
    `Title: ${resource.title}`,
    `Subject: ${resource.subject} (${resource.subjectCode})`,
    `Semester: ${resource.semester} | Unit: ${resource.unit}`,
    `Type: ${resource.type} | Author: ${resource.author}`,
    `Cache Key: ${resource.cacheKey}`,
    ``,
    `Description:`,
    resource.description || '',
    ``,
    `Key Study Highlights:`,
    ...(resource.previewHighlights || []).map((h, i) => `${i + 1}. ${h}`),
  ].join('\n');

  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${resource.cacheKey}_summary.txt`;
  a.click();
  URL.revokeObjectURL(url);
}
