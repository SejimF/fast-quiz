import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'

import { register as registerUser } from '../../api/auth'
import { TextField } from '../../components/TextField'
import { applyServerErrors } from './serverErrors'

// Mirrors backend rules; the username is lowercased by the server (decisions.md).
const schema = z.object({
  email: z.email('Введите корректный email'),
  username: z.string().regex(/^[A-Za-z0-9_]{3,32}$/, '3–32 символа: латиница, цифры и _'),
  display_name: z.string().trim().min(1, 'От 1 до 64 символов').max(64, 'От 1 до 64 символов'),
  password: z.string().min(8, 'Не короче 8 символов'),
})

type FormValues = z.infer<typeof schema>

const TAKEN: Partial<Record<keyof FormValues, string>> = {
  email: 'Этот email уже зарегистрирован',
  username: 'Это имя пользователя уже занято',
}

export function RegisterPage() {
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: '', username: '', display_name: '', password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    try {
      await registerUser(values)
      await navigate('/', { replace: true })
    } catch (error) {
      applyServerErrors(error, setError, Object.keys(schema.shape) as (keyof FormValues)[], TAKEN)
    }
  })

  return (
    <main className="mx-auto max-w-sm p-8">
      <h1 className="mb-6 text-2xl font-semibold text-slate-900">Регистрация</h1>
      <form noValidate onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-4">
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register('email')}
        />
        <TextField
          label="Имя пользователя"
          autoComplete="username"
          error={errors.username?.message}
          {...register('username')}
        />
        <TextField
          label="Отображаемое имя"
          autoComplete="nickname"
          error={errors.display_name?.message}
          {...register('display_name')}
        />
        <TextField
          label="Пароль"
          type="password"
          autoComplete="new-password"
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
          Зарегистрироваться
        </button>
      </form>
      <p className="mt-4 text-sm text-slate-600">
        Уже есть аккаунт?{' '}
        <Link to="/login" className="underline">
          Войти
        </Link>
      </p>
    </main>
  )
}
