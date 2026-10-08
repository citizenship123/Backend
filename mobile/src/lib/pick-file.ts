import * as DocumentPicker from 'expo-document-picker';

// The document pipeline reads these formats only; the server rejects the rest.
const EXTENSIONS = ['pdf', 'docx', 'txt', 'md'];
const MIME_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain',
  'text/markdown',
];

export type PickedFile =
  | { status: 'picked'; asset: DocumentPicker.DocumentPickerAsset }
  | { status: 'canceled' }
  | { status: 'unsupported' };

/** Let the user choose one study file. The extension is checked as well as the
 *  MIME filter, because some devices report Markdown files with a generic type. */
export async function pickStudyFile(): Promise<PickedFile> {
  const result = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: [...MIME_TYPES, '*/*'] });
  const asset = result.canceled ? null : result.assets[0];
  if (!asset) return { status: 'canceled' };
  const extension = asset.name.split('.').pop()?.toLowerCase() ?? '';
  return EXTENSIONS.includes(extension) ? { status: 'picked', asset } : { status: 'unsupported' };
}
