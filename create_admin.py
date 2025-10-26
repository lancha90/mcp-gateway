#!/usr/bin/env python3
"""
Script para crear hash de contraseña para usuarios admin del FastMCP Gateway

Uso:
    python create_admin.py <contraseña>
    python create_admin.py --interactive

Ejemplos:
    python create_admin.py mi-contraseña-segura
    python create_admin.py --interactive
"""

import sys
import getpass
import bcrypt


def create_password_hash(password: str) -> str:
    """
    Crear hash bcrypt de contraseña

    Args:
        password: Contraseña en texto plano

    Returns:
        Hash bcrypt
    """
    if len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres")

    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """
    Verificar que el hash sea correcto

    Args:
        password: Contraseña en texto plano
        hashed: Hash bcrypt

    Returns:
        True si coincide
    """
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))


def interactive_mode():
    """Modo interactivo para crear hash"""
    print("=" * 60)
    print("FastMCP Gateway - Generador de Contraseñas (Modo Interactivo)")
    print("=" * 60)
    print()

    # Solicitar contraseña
    while True:
        password = getpass.getpass("Ingresa la contraseña: ")
        if len(password) < 8:
            print("❌ La contraseña debe tener al menos 8 caracteres")
            continue

        password_confirm = getpass.getpass("Confirma la contraseña: ")
        if password != password_confirm:
            print("❌ Las contraseñas no coinciden")
            continue

        break

    # Generar hash
    print("\n⏳ Generando hash...")
    hash_result = create_password_hash(password)

    # Verificar
    print("✓ Verificando hash...")
    if verify_password(password, hash_result):
        print("✓ Hash verificado correctamente")
    else:
        print("❌ Error al verificar hash")
        sys.exit(1)

    # Mostrar resultado
    print("\n" + "=" * 60)
    print("✅ Hash de contraseña generado exitosamente")
    print("=" * 60)
    print(f"\nHash bcrypt:")
    print(hash_result)
    print(f"\nAgrega esta línea a tu archivo .env:")
    print(f"ADMIN_PASSWORD_HASH={hash_result}")
    print("\nO para operator:")
    print(f"OPERATOR_PASSWORD_HASH={hash_result}")
    print("\n" + "=" * 60)


def main():
    """Función principal"""
    if len(sys.argv) > 1 and sys.argv[1] in ['--interactive', '-i']:
        interactive_mode()
        return

    if len(sys.argv) != 2:
        print("Uso: python create_admin.py <contraseña>")
        print("  O: python create_admin.py --interactive")
        print()
        print("Ejemplos:")
        print("  python create_admin.py mi-contraseña-segura")
        print("  python create_admin.py --interactive")
        sys.exit(1)

    password = sys.argv[1]

    try:
        # Generar hash
        hash_result = create_password_hash(password)

        # Verificar
        if not verify_password(password, hash_result):
            print("❌ Error al verificar hash")
            sys.exit(1)

        # Mostrar resultado
        print()
        print("=" * 60)
        print("✅ Hash de contraseña generado exitosamente")
        print("=" * 60)
        print(f"\nHash bcrypt:")
        print(hash_result)
        print(f"\nAgrega esta línea a tu archivo .env:")
        print(f"ADMIN_PASSWORD_HASH={hash_result}")
        print("\nO para operator:")
        print(f"OPERATOR_PASSWORD_HASH={hash_result}")
        print("\n" + "=" * 60)
        print()

    except ValueError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error inesperado: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
