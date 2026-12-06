import { Outlet } from 'react-router'

import { Invitations } from '../features/rooms/Invitations'
import { CentrifugeProvider } from '../realtime/centrifuge'

export function AuthenticatedLayout() {
  return (
    <CentrifugeProvider>
      <Invitations />
      <Outlet />
    </CentrifugeProvider>
  )
}
