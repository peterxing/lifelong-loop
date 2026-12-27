#include "LLGameMode.h"

#include "EngineUtils.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpectatorPawn.h"
#include "LLCity.h"
#include "LLDirector.h"
#include "LLSky.h"

ALLGameMode::ALLGameMode()
{
	DefaultPawnClass = nullptr;
	HUDClass = nullptr;
	PlayerControllerClass = ALLController::StaticClass();
}

void ALLGameMode::StartPlay()
{
	// The level normally holds these; make them if someone opens an empty map.
	if (!ALLSky::Get(this))
	{
		GetWorld()->SpawnActor<ALLSky>();
	}
	if (!ALLCity::Get(this))
	{
		GetWorld()->SpawnActor<ALLCity>();
	}
	Super::StartPlay();
	GetWorld()->SpawnActor<ALLDirector>();
}
