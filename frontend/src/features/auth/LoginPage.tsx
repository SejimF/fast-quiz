import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'

import { login } from '../../api/auth'
import { ApiError } from '../../api/client'
import { TextField } from '../../components/TextField'
import { applyServerErrors } from './serverErrors'

const REQUIRED = 'Обязательное поле'

const schema = z.object({
  login: z.string().trim().min(1, REQUIRED),
  password: z.string().min(1, REQUIRED),
})

type FormValues = z.infer<typeof schema>

function redirectTarget(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const from = state.from
    if (typeof from === 'string' && from.startsWith('/') && from !== '/login') return from
  }
  return '/'
}

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { login: '', password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    try {
      await login(values)
      await navigate(redirectTarget(location.state), { replace: true })
    } catch (error) {
      if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
        setError('root', { message: 'Неверный логин или пароль' })
        return
      }
      applyServerErrors(error, setError, ['login', 'password'])
    }
  })

  return (
    <main className="mx-auto max-w-sm p-8">
      <h1 className="mb-6 text-2xl font-semibold text-slate-900">Вход</h1>
      <form noValidate onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-4">
        <TextField
          label="Email или имя пользователя"
          autoComplete="username"
          error={errors.login?.message}
          {...register('login')}
        />
        <TextField
          label="Пароль"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register('password')}
        />
        {errors.root && (
          <p role="alert" className="text-sm text-red-600">
            {errors.root.message}
          </p>
        )}
        <button
          type="submit"
          disabled={isSubmitting}
          className="rounded-md bg-slate-900 px-4 py-2 text-white disabled:opacity-50"
        >
          Войти
        </button>
      </form>
      <p className="mt-4 text-sm text-slate-600">
        Нет аккаунта?{' '}
        <Link to="/register" className="underline">
          Зарегистрироваться
        </Link>
      </p>
    </main>
  )
}
