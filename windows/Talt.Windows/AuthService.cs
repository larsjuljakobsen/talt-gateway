using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Identity.Client;
using Microsoft.Identity.Client.Broker;
using Talt.Core;

namespace Talt;

/// <summary>
/// Login med organisationens Entra ID via Windows' egen kontohåndtering (WAM).
/// Brugeren er normalt allerede logget ind på Windows, så der vises intet login.
/// Adresse, klient-id og scope hentes fra gatewayen, så IT kun skal sætte gatewayens adresse.
/// </summary>
public sealed class AuthService
{
    readonly SemaphoreSlim _lock = new(1, 1);
    IPublicClientApplication? _app;
    AuthConfig? _cfg;
    string[] _scopes = Array.Empty<string>();
    public Func<IntPtr>? Owner { get; set; }
    public string UserName { get; private set; } = "";
    public bool NoLogin => _cfg?.Mode == "none";

    public async Task ConfigureAsync(string gatewayUrl, CancellationToken ct = default)
    {
        _cfg = await GatewayClient.GetAuthConfigAsync(gatewayUrl, ct);
        if (NoLogin) { _app = null; return; }
        // MSAL vil have authority uden /v2.0
        var authority = _cfg.Authority.TrimEnd('/');
        if (authority.EndsWith("/v2.0", StringComparison.OrdinalIgnoreCase)) authority = authority[..^5];
        _scopes = _cfg.Scope.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        _app = PublicClientApplicationBuilder.Create(_cfg.ClientId)
            .WithAuthority(authority)
            .WithDefaultRedirectUri()
            .WithBroker(new BrokerOptions(BrokerOptions.OperatingSystems.Windows) { Title = "Talt" })
            .WithParentActivityOrWindow(() => Owner?.Invoke() ?? Native.GetForegroundWindow())
            .Build();
    }

    /// <summary>Henter et gyldigt token. Interaktivt login kun, hvis Windows-kontoen ikke rækker.</summary>
    public async Task<string?> TokenAsync(CancellationToken ct, bool allowInteractive = true)
    {
        if (NoLogin) return null;
        if (_app is null) throw new GatewayException("Talt er ikke sat op endnu", "setup", 0);
        await _lock.WaitAsync(ct);
        try
        {
            var account = (await _app.GetAccountsAsync()).FirstOrDefault() ?? PublicClientApplication.OperatingSystemAccount;
            try
            {
                var r = await _app.AcquireTokenSilent(_scopes, account).ExecuteAsync(ct);
                UserName = r.Account?.Username ?? UserName;
                return r.AccessToken;
            }
            catch (MsalUiRequiredException) when (allowInteractive)
            {
                var r = await _app.AcquireTokenInteractive(_scopes).WithAccount(account).ExecuteAsync(ct);
                UserName = r.Account?.Username ?? "";
                return r.AccessToken;
            }
        }
        catch (MsalUiRequiredException) { throw new GatewayException("Log ind for at bruge Talt", "auth", 401); }
        catch (MsalClientException e) when (e.ErrorCode == "authentication_canceled") { throw new GatewayException("Login blev afbrudt", "auth", 401); }
        catch (MsalException e) { Log.Write("login fejlede: " + e.ErrorCode); throw new GatewayException("Login fejlede: " + e.ErrorCode, "auth", 401); }
        finally { _lock.Release(); }
    }

    public async Task SignOutAsync()
    {
        if (_app is null) return;
        foreach (var a in await _app.GetAccountsAsync()) await _app.RemoveAsync(a);
        UserName = "";
    }
}
