import { useCallback } from 'react'
import { useDropzone } from 'react-dropzone'

export default function PhotoDropzone({ onFiles, uploading }) {
  const onDrop = useCallback(
    (accepted) => {
      if (accepted.length) onFiles(accepted)
    },
    [onFiles],
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'image/*': [], 'application/zip': ['.zip'], 'application/x-zip-compressed': ['.zip'] },
    disabled: uploading,
  })

  return (
    <div
      {...getRootProps()}
      className={`flex flex-col items-center gap-2.5 rounded-xl border-[1.5px] border-dashed px-9 py-9 text-center transition-colors ${
        isDragActive ? 'border-gold bg-surface' : 'border-border bg-surface'
      } ${uploading ? 'opacity-60' : 'cursor-pointer'}`}
    >
      <input {...getInputProps()} />
      <svg width="30" height="30" viewBox="0 0 24 24" fill="none">
        <path d="M12 16V4M12 4L7 9M12 4l5 5" stroke="var(--color-muted)" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" stroke="var(--color-muted)" strokeWidth="1.4" strokeLinecap="round" />
      </svg>
      <p className="text-[13.5px] text-muted">
        {uploading
          ? 'Se încarcă...'
          : (
            <>
              Trage pozele (sau o arhivă .zip) aici sau{' '}
              <span className="text-gold underline underline-offset-3">click pentru a încărca</span>
            </>
          )}
      </p>
    </div>
  )
}
