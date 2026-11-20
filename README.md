```
 ___  ___
|   \/   |
|  .  .  |  ___   _ __   ___  _   _
|  |\/|  | / _ \ | '__| / _ \| | | |
|  |  |  || (_) || |   |  __/| |_| |
\_ |  |__/ \___/ |_|    \___| \__, |
                               __/ |
                              |___/
                              
```

你暂时没有任何必要理会这个东西


> Morey has always prioritized user privacy, anonymity, and security. This means that server-side registration requires PoW rather than any information that could involve personal details, such as email addresses, passport/ID numbers, or even usernames and passwords.

> Morey's login process places the same emphasis on privacy and security. After registering, you will receive a UUID and a TOTP-Key. Interestingly, as a user, you don't need to worry about this, because logging in is the client's responsibility. From the user's perspective, you only need to select a server and select an account to join the server and log in correctly.

> TOTP and UserID do not contain any private information, and at the same time, the responsibility for remembering these things lies with the client rather than the user. This means that the client manages its own account authentication, and making users remember and compute TOTP themselves is extremely irresponsible.

> The client is responsible for the user experience, and it has nothing to do with the server. This means that saving, migrating, and properly protecting local account information is the client's obligation.

> Regarding client-side registration and login, the client should record the account information (UUID | TOTP-KEY) given by each server after registering with that server, and handle the login process itself as well as compute the TOTP code when logging in. The complexity of user operations should be reduced to a minimum — that is, registration and login should be something that can be completed with just a single click, and there is no obligation or right to require users to input any private or real-name information.

> The user's account information should be kept secure; if possible, the plaintext of the user's account information should never exist on the disk at any time. This means that capable clients should at least employ symmetric encryption and ensure that plaintext never touches the disk — for example, using a key derived via Argon2id from a password entered by the user to encrypt and decrypt the user's account information. At the same time, the password entered by the user should also never be written to disk. In principle, the user only needs to remember a single password and keep it in their own head.