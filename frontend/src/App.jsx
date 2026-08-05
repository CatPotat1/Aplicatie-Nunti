import { Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, RequireAuth } from './admin/AuthContext'
import LoginPage from './admin/LoginPage'
import WeddingsListPage from './admin/WeddingsListPage'
import WeddingFormPage from './admin/WeddingFormPage'
import PeopleManagerPage from './admin/PeopleManagerPage'
import FoldersManagerPage from './admin/FoldersManagerPage'
import FolderDetailPage from './admin/FolderDetailPage'
import WeddingPage from './public/WeddingPage'

function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-6 text-center font-sans text-ink">
      <div>
        <p className="font-serif text-3xl">Pagina nu a fost găsită</p>
        <p className="mt-2 text-sm text-muted">Verifică link-ul primit de la fotograf.</p>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<Navigate to="/studio/login" replace />} />
        <Route path="/nunta/:slug" element={<WeddingPage />} />

        <Route path="/studio/login" element={<LoginPage />} />
        <Route
          path="/studio/nunti"
          element={
            <RequireAuth>
              <WeddingsListPage />
            </RequireAuth>
          }
        />
        <Route
          path="/studio/nunti/noua"
          element={
            <RequireAuth>
              <WeddingFormPage mode="create" />
            </RequireAuth>
          }
        />
        <Route
          path="/studio/nunti/:id"
          element={
            <RequireAuth>
              <WeddingFormPage mode="edit" />
            </RequireAuth>
          }
        />
        <Route
          path="/studio/nunti/:id/persoane"
          element={
            <RequireAuth>
              <PeopleManagerPage />
            </RequireAuth>
          }
        />
        <Route
          path="/studio/nunti/:id/foldere"
          element={
            <RequireAuth>
              <FoldersManagerPage />
            </RequireAuth>
          }
        />
        <Route
          path="/studio/nunti/:id/foldere/:folderId"
          element={
            <RequireAuth>
              <FolderDetailPage />
            </RequireAuth>
          }
        />

        <Route path="*" element={<NotFound />} />
      </Routes>
    </AuthProvider>
  )
}
